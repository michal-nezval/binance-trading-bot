"""Virtuální bot 94: tržně neutrální portfolio perpetualů. Čte jen veřejná data, žádné pokyny na burzu neposílá.

    python bot94.py --once      jeden průchod (ocenění, financování, případná denní obměna)
    python bot94.py --watch     trvalý provoz
    python bot94.py --status    výpis stavu
    python bot94.py --resume    obnovení po zastavení ochranou účtu (propad se počítá znovu od současné hodnoty)
"""
import argparse, csv, hashlib, io, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
import numpy as np
import pandas as pd
import kontrola
import portfolio

ROOT = Path(__file__).resolve().parent
DATA, REPORT, MODELS = ROOT / "data" / "bot94", ROOT / "reports" / "bot94", ROOT / "models94"
# Pravidla a modely verzí. Verze 93 používá z modelů 94 jen koš 60 měn, 97 má jeden model pro všechny koše.
VERSIONS = {"94": ("plan94.json", MODELS), "93": ("plan93.json", MODELS), "97": ("plan97-nova.json", ROOT / "models97"),
            "99": ("plan94.json", MODELS),      # 94 a k ní dvě třetiny složky nově zalistovaných kontraktů (nove99.py)
            "94x2": ("plan94.json", MODELS),    # 94 s dvojnásobnými pozicemi, tedy i dvojnásobným rizikem
            "97EU": ("plan97-nova.json", ROOT / "models97"),    # 97 na cenách a výběru Krakenu (eu105.py)
            "97EU100": ("plan97-nova.json", ROOT / "models97"), # totéž se 100 USD
            "94C": ("plan94.json", MODELS),     # 94 a čtvrtina skóre z podílu Coinbase na obratu (coinbase109.py)
            "97EU100C": ("plan97-nova.json", ROOT / "models97"),     # 97EU100 se stejným signálem
            "97EU2C": ("plan97-nova.json", ROOT / "models97")}      # totéž na Krakenu a OKX zároveň
DAY, HOUR = 86_400_000, 3_600_000
CAPITAL, FEE = 10_000.0, .0005
BAND, MINIMUM = .001, 10.0      # změna aspoň 0,1 % účtu a 10 USDT
STOP = .20                      # propad účtu, při kterém bot vše uzavře a čeká na člověka
RISK = {"94x2": (2.0, 2 * STOP), "97EU": (1.5, STOP), "97EU100": (1.5, STOP), "97EU100C": (1.5, STOP), "97EU2C": (1.5, STOP)}      # násobek pozic a propad, při kterém se vše zavře
SMALL = {"97EU100": 100.0, "97EU100C": 100.0, "97EU2C": 100.0}      # počáteční kapitál, pokud není CAPITAL
CANDIDATES, HISTORY = 260, 200
SETTLE = 120_000                # první dvě minuty hodiny počkat na zveřejnění sazby financování
SCALES = ("1000000", "1000", "1M")


class Refused(OSError):
    """Burza dotaz odmítla (4xx). Opakování nepomůže, na rozdíl od výpadku spojení."""


class Binance:
    """Veřejné koncové body bez klíče."""
    FUT, SPOT = "https://fapi.binance.com", "https://data-api.binance.vision"

    def __init__(self):
        import requests
        self.http = requests.Session()
        self.http.headers["User-Agent"] = "paper-bot"
        self.quiet = 0.0                                # do kdy po překročení limitu nic neposílat

    def get(self, base, path, **query):
        for k in range(4):
            if time.monotonic() < self.quiet:
                raise RuntimeError("Čekání po překročení limitu požadavků Binance")
            try:
                r = self.http.get(base + path, params=query, timeout=20)
                if r.status_code == 451:
                    raise RuntimeError(f"Binance z tohoto místa data neposkytuje (451): {base}")
                if r.status_code in (418, 429):
                    self.quiet = time.monotonic() + max(60, int(r.headers.get("Retry-After") or 0))
                    raise RuntimeError(f"Limit požadavků Binance ({r.status_code})")
                if 400 <= r.status_code < 500:
                    raise Refused(f"{r.status_code} {path} {query.get('symbol', '')}")
                r.raise_for_status()
                return r.json()
            except Refused:
                raise
            except (OSError, ValueError):
                if k == 3:
                    raise
                time.sleep(2 ** k)

    def now(self):
        return int(self.get(self.FUT, "/fapi/v1/time")["serverTime"])

    def contracts(self):
        out = {}
        for s in self.get(self.FUT, "/fapi/v1/exchangeInfo")["symbols"]:
            if s["quoteAsset"] == "USDT" and s["contractType"] == "PERPETUAL" and s["status"] == "TRADING" and s.get("underlyingType", "COIN") == "COIN":
                f = {x["filterType"]: x for x in s["filters"]}
                lot = f.get("MARKET_LOT_SIZE") or f["LOT_SIZE"]
                step = max(float(lot["stepSize"]), float(f["LOT_SIZE"]["stepSize"]))
                out[s["symbol"]] = dict(base=s["baseAsset"], onboard=int(s["onboardDate"]), step=step, minimum=float(f.get("MIN_NOTIONAL", {}).get("notional", 5)))
        return out

    def spot_bases(self):
        return {s["baseAsset"] for s in self.get(self.SPOT, "/api/v3/exchangeInfo", permissions="SPOT")["symbols"]
                if s["quoteAsset"] in ("USDT", "USDC") and s["status"] == "TRADING"}

    def turnover(self):
        return {x["symbol"]: float(x["quoteVolume"]) for x in self.get(self.FUT, "/fapi/v1/ticker/24hr")}

    def days(self, symbol, end):
        rows = self.get(self.FUT, "/fapi/v1/klines", symbol=symbol, interval="1d", limit=HISTORY + 1, endTime=end - 1)
        return [(int(r[0]), float(r[2]), float(r[4]), float(r[7])) for r in rows if r[6] < end]

    def funding(self, symbol, start, end):
        rows = []
        while True:                                     # kontrakty s hodinovou platbou přesáhnou tisíc řádků
            part = self.get(self.FUT, "/fapi/v1/fundingRate", symbol=symbol, startTime=start, endTime=end, limit=1000)
            rows += part
            if len(part) < 1000:
                break
            start = int(part[-1]["fundingTime"]) + 1
        return [(int(r["fundingTime"]), float(r["fundingRate"]), float(r["markPrice"] or 0)) for r in rows]

    def marks(self):
        return {x["symbol"]: float(x["markPrice"]) for x in self.get(self.FUT, "/fapi/v1/premiumIndex")}

    def book(self, symbol):
        x = self.get(self.FUT, "/fapi/v1/depth", symbol=symbol, limit=100)
        return [(float(a), float(b)) for a, b in x["bids"]], [(float(a), float(b)) for a, b in x["asks"]]


def spot_base(base, spots):
    if base in spots:
        return base
    for s in SCALES:
        if base.startswith(s) and base[len(s):] in spots:
            return base[len(s):]
    return None


def newest(folder, day):
    """Popis nejnovějšího modelu, který směl v daný den existovat. Pozdější model by znal budoucnost."""
    good = [f for f in Path(folder).glob("????-??-??.json") if f.stem <= stamp(day)[:10]]
    if not good:
        raise ValueError(f"Pro {stamp(day)[:10]} není ve složce {Path(folder).name} žádný model")
    return max(good)


def models(file, counts):
    """Stromy pro velikosti koše `counts`: {počet měn: [model pro každý výhled]}. Otisk chrání před poškozením i záměnou."""
    import lightgbm as lgb
    meta = json.loads(file.read_text(encoding="utf-8"))
    out = {}
    for key, f in meta["files"].items():
        head = key.split("-")[0]
        use = counts if head == "vse" else [int(head)] if int(head) in counts else []
        if not use:
            continue
        raw = (file.parent / f["name"]).read_bytes()
        if hashlib.sha256(raw).hexdigest() != f["sha256"]:
            raise ValueError("Model neodpovídá otisku: " + f["name"])
        tree = lgb.Booster(model_str=raw.decode())
        for count in use:
            out.setdefault(count, []).append(tree)
    if sorted(out) != sorted(counts):
        raise ValueError("Modely neodpovídají velikostem koše v plánu")
    return meta, out


def panel(api, end, contracts, spots, keep=(), births=None):
    """Denní tabulky ve stejném tvaru, jaký používá výzkum. Poslední řádek je den končící v `end`."""
    import cross93 as x
    import trend91 as t
    from panel91 import tradable
    if "BTCUSDT" not in contracts:
        raise ValueError("Seznam kontraktů je neúplný, rozhodnutí se odkládá")
    turnover = api.turnover()
    good = [s for s, c in contracts.items() if tradable(c["base"]) and spot_base(c["base"], spots)]
    good = sorted(good, key=lambda s: -turnover.get(s, 0))[:CANDIDATES]
    good = sorted(set(good) | {"BTCUSDT"} | (set(keep) & set(contracts)))
    with ThreadPoolExecutor(6) as ex:
        bars = list(ex.map(lambda s: api.days(s, end), good))
        paid = list(ex.map(lambda s: api.funding(s, end - 60 * DAY, end), good))
    n, m = HISTORY, len(good)
    first = end - n * DAY
    d = {k: np.full((n, m), np.nan, np.float32) for k in ("high", "close")}
    quote, fund, age = np.zeros((n, m)), np.zeros((n, m)), np.zeros((n, m), np.int32)
    for j, s in enumerate(good):
        for at, high, close, q in bars[j]:
            i = (at - first) // DAY
            if 0 <= i < n and q > 0:
                d["high"][i, j], d["close"][i, j], quote[i, j] = high, close, q
        for at, rate, _ in paid[j]:
            i = ((at + HOUR // 2) // HOUR * HOUR - first) // DAY
            if 0 <= i < n:
                fund[i, j] += rate
        # Výzkum počítá stáří znovu po výpadku archivu. Bez stejného začátku by stromy dostaly jiné číslo než při učení.
        born = max(contracts[s]["onboard"] // DAY * DAY, (births or {}).get(spot_base(contracts[s]["base"], spots) or contracts[s]["base"], 0))
        age[:, j] = np.maximum(0, (first + np.arange(n) * DAY - born) // DAY + 1) * ~np.isnan(d["close"][:, j])
    p = object.__new__(x.Panel)
    p.names = ["BTC" if s == "BTCUSDT" else s for s in good]
    p.symbols, p.n = good, n
    p.d = dict(d, quote=quote, fresh=~np.isnan(d["close"]))
    p.index = pd.to_datetime(first + (np.arange(n) + 1) * DAY, unit="ms")
    p.liquid, p.age, p.fund = t.rolling_median(quote, 30), age, fund
    p.close = pd.DataFrame(d["close"].astype(float)).ffill(limit=2).to_numpy()
    # Měna bez spotového páru se sem dostane jen jako držená pozice, která se má uzavřít.
    allowed = np.array([bool(tradable(contracts[s]["base"]) and spot_base(contracts[s]["base"], spots)) for s in good])
    p.crypto = np.broadcast_to(allowed, (n, m))
    if (p.d["fresh"][-1]).sum() < 40 or not p.d["fresh"][-1, good.index("BTCUSDT")]:
        raise ValueError("Neúplná denní data, rozhodnutí se odkládá")
    return p


def targets(p, plan, boosters, allow=None, extra=None):
    """Cílové váhy posledního dne. Vyhlazení se přepočítá z posledních 90 dní, stav na disku k tomu není potřeba. `extra` je signál navíc a jeho podíl."""
    import cross93 as x
    import model93 as m
    import neutral94 as v
    f, keep = x.features(p), slice(p.n - 90, p.n)
    scores, oks = [], []
    for count, trees in sorted(boosters.items()):
        ok = p.universe(count, plan["age"], plan["floor"])
        r = m.ranks(p, f, ok)
        z = m.table(r, ok, m.state(p, ok))[keep]
        raw = [np.where(ok[keep], b.predict(z.reshape(-1, z.shape[-1])).reshape(90, -1), np.nan) for b in trees]
        n = lambda a: x.rank(np.where(ok[keep], a, np.nan), ok[keep])
        scores.append(n(n(m.fixed(r)[keep]) + n(np.mean([n(a) for a in raw], 0))))
        if extra is not None:
            scores[-1] = n((1 - extra[1]) * scores[-1] + extra[1] * n(n(extra[0][keep])))
        oks.append(ok[keep])
    if allow is not None:                               # pořadí se počítá v celém trhu, obchodovat jde jen část
        oks = [ok & allow for ok in oks]
    beta = v.betas(p.close, p.universe(60, plan["age"], plan["floor"]))[keep] if plan.get("neutral") else None
    return v.weights(scores, oks, p.sigma()[keep], beta, plan["smooth"])[-1]


def sweep(levels, qty):
    """Průchod knihou. Vrací vyplněné množství a průměrnou cenu, hloubku nikdy nedomýšlí."""
    left = qty
    value = 0.0
    for price, size in levels:
        take = min(left, size)
        value += take * price
        left -= take
        if left <= 1e-15:
            break
    done = qty - left
    return done, value / done if done > 0 else 0.0


def fresh(now, capital=CAPITAL):
    return dict(version=1, start=now, capital=capital, cash=capital, units={}, peak=capital, equity=capital, last_day=None, funded=now, halted=False,
                fees=0.0, funding=0.0, slippage=0.0, trades=0, btc=None, marks={}, entry={})


class Bot:
    def __init__(self, api, data=DATA, report=REPORT, version="94"):
        self.api, self.data, self.report = api, Path(data), Path(report)
        self.data.mkdir(parents=True, exist_ok=True)
        self.report.mkdir(parents=True, exist_ok=True)
        self.file = self.data / "state.json"
        self.s = self.load()
        self.version, (plan, self.models) = version, VERSIONS[version]
        self.scale, self.stop = RISK.get(version, (1.0, STOP))
        self.store = None               # soubor s posledními daty Coinbase, jen u bota v počítači
        self.mark, self.meta, self.boosters = None, None, None
        self.plan = json.loads((ROOT / plan).read_text(encoding="utf-8"))["hlavni"]

    def refresh(self, now):
        """Nový model se načte sám, bez restartu."""
        file = newest(self.models, now)
        mark = (file.name, file.read_bytes())
        if mark != self.mark:
            self.meta, self.boosters = models(file, self.plan.get("counts") or [self.plan["count"]])
            self.mark = mark

    def load(self):
        """Poslední úplný stav. Poškozený soubor nahradí záloha z předchozího zápisu."""
        found = False
        for f in (self.file, self.file.with_suffix(".bak")):
            if f.exists():
                found = True
                try:
                    return json.loads(f.read_text(encoding="utf-8"))
                except ValueError:
                    say("poškozený soubor", f.name)
                    os.replace(f, f.with_name(f.stem + "-poskozeny" + f.suffix))     # další zápis by jím přepsal dobrou zálohu
        if found or list(self.data.glob(self.file.stem + "-poskozeny*")):
            raise ValueError("Stav účtu nejde přečíst ani ze zálohy, nový účet se tiše nezakládá")
        return None

    def save(self):
        tmp = self.file.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as h:
            h.write(json.dumps(self.s, indent=1))
            h.flush()
            os.fsync(h.fileno())
        if self.file.exists():
            os.replace(self.file, self.file.with_suffix(".bak"))
        os.replace(tmp, self.file)

    def append(self, name, row):
        """Řádky se ukládají se stavem a do tabulek se přepíšou až potom. Po chybě průchodu zmizí spolu s ním."""
        self.s.setdefault("pending", []).append([name, row])

    def flush(self):
        """Zápis do tabulek. Když je soubor zamčený (třeba otevřený v Excelu), řádky počkají ve stavu."""
        left = []
        for name in dict.fromkeys(n for n, _ in self.s.get("pending", [])):
            rows = [r for n, r in self.s["pending"] if n == name]
            f = self.data / name
            try:
                old = f.read_bytes() if f.exists() else b""
                tail = set(old[-400 * len(rows) - 400:].decode("utf-8", "replace").splitlines())
                text = io.StringIO()
                w = csv.DictWriter(text, list(rows[0]), lineterminator="\n")
                if not old:
                    w.writeheader()
                w.writerows(rows)
                lines = [k for k in text.getvalue().splitlines() if k not in tail]
                with f.open("ab") as h:
                    if old and not old.endswith(b"\n"):    # nedopsaný řádek po výpadku proudu
                        h.write(b"\n")
                    h.write("".join(k + "\n" for k in lines).encode())
                    h.flush()
                    os.fsync(h.fileno())
            except OSError as e:
                say("tabulka čeká na zápis", name, type(e).__name__)
                left += [[name, r] for r in rows]
        self.s["pending"] = left

    def value(self):
        s = self.s
        return s["cash"] + sum(q * s["marks"][a] for a, q in s["units"].items())

    def step(self):
        now = self.api.now()
        self.refresh(now)
        if self.s is None:
            self.s = fresh(now, SMALL.get(self.version, CAPITAL))
        s = self.s
        marks = {a: v for a, v in self.api.marks().items() if v > 0}
        s["marks"] = {a: marks.get(a) or s["marks"][a] for a in s["units"]}
        s["btc_last"] = marks.get("BTCUSDT") or s.get("btc_last") or s["marks"].get("BTCUSDT", 0)
        s["btc"] = s["btc"] or s["btc_last"]
        self.collect(now)
        s["equity"] = self.value()
        s["peak"] = max(s["peak"], s["equity"])
        day = now // DAY * DAY
        ready = now % HOUR >= SETTLE                    # nejdřív financování za držené pozice, teprve potom obchody
        if ready and (s["halted"] or s["equity"] < s["peak"] * (1 - self.stop)):
            if not s["halted"]:
                s["halted"], s["retry"] = True, {}
                self.save()                             # zastavení platí, i kdyby zavírání selhalo
            if s["units"]:                              # zbytek po tenké knize nebo výpadku se zavírá i v dalších průchodech
                self.rebalance(now, {}, "ochrana účtu")
        elif ready and s["last_day"] != day:
            self.decide(now, day, marks)
        elif ready and s.get("retry"):                  # kontrakty, na které při denní obměně neodpověděla kniha
            self.rebalance(now, s["retry"], "denní obměna", only=set(s["retry"]))
        s["equity"] = self.value()
        if not np.isfinite(s["equity"]) or s["equity"] <= 0:
            raise ValueError("Neplatné ocenění účtu, průchod se nezapíše")
        s["seen"] = now
        self.append("equity.csv", dict(time=now, utc=stamp(now), equity=round(s["equity"], 4), btc=s["btc_last"],
                                       gross=round(sum(abs(q) * s["marks"][a] for a, q in s["units"].items()) / s["equity"], 4),
                                       net=round(sum(q * s["marks"][a] for a, q in s["units"].items()) / s["equity"], 4), positions=len(s["units"])))
        self.save()
        self.flush()
        self.save()
        try:
            self.write()
        except (OSError, ValueError) as e:              # přehled nesmí zastavit účet
            say("přehled se nezapsal", type(e).__name__, e)
        return s

    def collect(self, now):
        """Platby financování od poslední kontroly, i když bot mezitím neběžel. Pozice se bez bota nemění."""
        s = self.s
        if not s["units"]:
            s["funded"] = now
            return
        if now // HOUR == s["funded"] // HOUR or now % HOUR < SETTLE:
            return
        pays = getattr(self.api, "paid", self.api.funding)     # účet na jiné burze platí její sazby
        def ask(a):
            try:
                return pays(a, s["funded"] + 1, now)
            except Refused as e:                        # výpadek spojení naopak zruší celý průchod a platby se doplní příště
                return e
        with ThreadPoolExecutor(6) as ex:
            rows = list(ex.map(ask, s["units"]))
        if any(isinstance(r, Refused) for r in rows):
            live = self.api.contracts()
            for a, r in zip(s["units"], rows):
                if isinstance(r, Refused):
                    if a in live:
                        raise r
                    say("zrušený kontrakt nemá historii financování", a)     # vypořádá ho denní obměna
            rows = [[] if isinstance(r, Refused) else r for r in rows]
        for (a, q), row in zip(s["units"].items(), rows):
            for at, rate, mark in row:
                x = -q * (mark or s["marks"][a]) * rate
                s["cash"] += x
                s["funding"] += x
                self.append("funding.csv", dict(time=at, utc=stamp(at), symbol=a, units=q, rate=rate, amount=round(x, 8)))
        s["funded"] = now

    def decide(self, now, day, marks):
        contracts, spots = self.api.contracts(), self.api.spot_bases()
        p = panel(self.api, day, contracts, spots, self.s["units"], self.meta.get("born"))
        extra = None
        if self.version.endswith("C"):
            import coinbase109 as c
            coins = [spot_base(contracts[a]["base"], spots) or contracts[a]["base"] for a in p.symbols]
            ok = p.universe(100, self.plan["age"], self.plan["floor"])
            used = [q for q, k in zip(coins, ok[-90:].any(0)) if k]
            extra = c.signal(p, coins, ok, c.candles(used, day, self.store)), c.SHARE
        w = targets(p, self.plan, self.boosters, self.api.allow(p.symbols, day) if self.version.startswith("97EU") else None, extra)
        if self.version == "99":
            import nove99
            born = {a: c["onboard"] for a, c in contracts.items()}
            new = nove99.young(p, day, born, self.api.turnover(), marks, self.s.setdefault("mladi", {}))
            w = nove99.together(w[None], dict(w=new[None]))[0]
        w = w * self.scale
        goal = {a: float(v) for a, v in zip(p.symbols, w) if abs(v) > 1e-9}
        # Záznam rozhodnutí vzniká před plněním, aby se nedal zpětně upravit podle výsledku.
        risk = self.risk(p, sorted(set(goal) | set(self.s["units"]))) if self.version in SMALL else {}
        text = json.dumps(dict(time=now, day=stamp(day), model=self.meta["quarter"], delay_minutes=round((now - day) / 60000, 1),
                               weights={a: round(v, 6) for a, v in goal.items()}) | (dict(coinbase=int(np.isfinite(extra[0][-1]).sum())) if extra else {}) | (dict(risk=risk) if risk else {}), sort_keys=True)
        folder = self.data / "decisions"
        folder.mkdir(exist_ok=True)
        (folder / f"{stamp(day)[:10]}.json").write_text(text, encoding="utf-8")
        if self.version in SMALL:
            goal = self.whole(goal, contracts, marks, risk)
        self.rebalance(now, goal, "denní obměna", contracts, marks)
        self.s["last_day"] = day

    def risk(self, p, names):
        """{kontrakt: [roční kolísání, citlivost na trh, náklady obchodu]} pro zaokrouhlení, zde i v obchod.py."""
        import neutral94 as v
        sigma, beta = p.sigma()[-1], v.betas(p.close, p.universe(60, self.plan["age"], self.plan["floor"]))[-1]
        half, col = getattr(self.api, "half", lambda a: .0005), {a: j for j, a in enumerate(p.symbols)}
        return {a: [round(float(x), 6) for x in (np.clip(np.nan_to_num(sigma[col[a]], nan=1.0), .3, 3), beta[col[a]], FEE + half(a))] for a in names if a in col}

    def whole(self, goal, contracts, marks, risk):
        """Malý účet: cílové váhy převedené na celé kusy tak, aby se chyby zaokrouhlení vyrovnaly (pokus 128)."""
        import kusy128
        s = self.s
        price = {a: marks.get(a) or s["marks"].get(a) for a in set(goal) | set(s["units"])}
        names = sorted(a for a, m in price.items() if m and a in contracts and a in risk)
        of = lambda f: np.array([f(a) for a in names], float)
        mark, lot = of(lambda a: price[a]), of(lambda a: contracts[a]["step"])
        units = kusy128.balance(of(lambda a: goal.get(a, 0.0)) * s["equity"] / mark, of(lambda a: s["units"].get(a, 0.0)), mark, lot,
                                *(of(lambda a: risk[a][k]) for k in range(3)), s["equity"])
        return {a: float(q * m / s["equity"]) for a, q, m in zip(names, units, mark)} | {a: w for a, w in goal.items() if a not in names}

    def rebalance(self, now, goal, why, contracts=None, marks=None, only=None):
        s = self.s
        contracts = contracts or self.api.contracts()
        marks = marks or {a: v for a, v in self.api.marks().items() if v > 0}
        absent = s.setdefault("absent", {})
        for a in list(absent):
            if a in contracts or a not in s["units"]:
                del absent[a]
        value = s["equity"]
        retry = {}
        for a in sorted(set(goal) | set(s["units"])):
            if only is not None and a not in only:
                continue
            held = s["units"].get(a, 0.0)
            if a not in contracts:
                if now - absent.setdefault(a, now) < DAY // 2:
                    continue                            # krátké pozastavení ještě neznamená zrušení
                price = s["marks"][a] * (1 - .02 * np.sign(held))
                self.fill(now, a, -held, price, s["marks"][a], "zrušený kontrakt")   # poslední cena se srážkou 2 %
                continue
            mark = marks.get(a) or s["marks"].get(a)
            if not mark:
                continue
            s["marks"][a] = mark
            want = goal.get(a, 0.0) * value / mark
            step = contracts[a]["step"]
            change = want - held
            limit = max(BAND * value, MINIMUM * s.get("capital", CAPITAL) / CAPITAL, contracts[a]["minimum"])
            closing, small = want == 0, self.version in SMALL
            if not closing and abs(change) * mark < limit * (.5 if small else 1):
                continue
            # Cíl malého účtu už je v celých kusech, cena se od rozhodnutí mohla jen nepatrně pohnout.
            count = abs(change) / step
            qty = abs(held) if closing else round((np.round(count) if small else np.floor(count + 1e-9)) * step, 12)
            if qty <= 0:
                continue
            try:
                bids, asks = self.api.book(a)
            except OSError as e:                        # jeden kontrakt nesmí zablokovat ostatní
                say("kniha neodpověděla", a, type(e).__name__)
                retry[a] = goal.get(a, 0.0)
                continue
            done, price = sweep(asks if change > 0 else bids, qty)
            if done > 0 and bids and asks:
                self.fill(now, a, done if change > 0 else -done, price, (bids[0][0] + asks[0][0]) / 2, why)
        s["marks"] = {a: s["marks"][a] for a in s["units"]}
        s["retry"] = retry

    def fill(self, now, a, qty, price, mid, why):
        s = self.s
        held = s["units"].get(a, 0.0)
        fee = abs(qty) * price * FEE
        basis, pnl = s["entry"].get(a, 0.0), 0.0
        if held * qty < 0:                              # zmenšení nebo otočení pozice
            part = min(abs(qty), abs(held)) * np.sign(held)
            pnl = part * (price - basis)
        after = held + qty
        if held * after <= 0:
            basis = price
        elif abs(after) > abs(held):
            basis = (held * basis + qty * price) / after
        s["cash"] -= qty * price + fee
        slip = qty * (price - mid)
        s["fees"] += fee
        s["slippage"] += slip
        s["trades"] += 1
        if abs(after) * price < 1e-6:
            s["units"].pop(a, None)
            s["entry"].pop(a, None)
        else:
            s["units"][a], s["entry"][a] = after, float(basis)
            s["marks"][a] = s["marks"].get(a, mid)
        self.append("trades.csv", dict(time=now, utc=stamp(now), symbol=a, side="nákup" if qty > 0 else "prodej", qty=abs(qty), price=price, value=round(abs(qty) * price, 4),
                                       fee=round(fee, 6), slip_bp=round(slip / (abs(qty) * mid) * 1e4, 3), pnl=round(float(pnl), 6), reason=why))

    def write(self):
        """Přehled pro člověka."""
        s = self.s
        capital = s.get("capital", CAPITAL)
        e = pd.read_csv(self.data / "equity.csv", on_bad_lines="skip")
        daily = e.assign(day=e.utc.str[:10]).groupby("day").equity.last()
        down = 1 - e.equity / e.equity.cummax().clip(lower=capital)
        t = pd.read_csv(self.data / "trades.csv", on_bad_lines="skip") if (self.data / "trades.csv").exists() else pd.DataFrame(columns=["value", "slip_bp", "utc"])
        slip = (t.slip_bp * t.value).sum() / t.value.sum() if len(t) else 0
        rows = sorted(((a, q * s["marks"][a], (s["marks"][a] - s["entry"][a]) * q) for a, q in s["units"].items()), key=lambda v: -v[1])
        num = lambda v, k=2: f"{v:,.{k}f}".replace(",", " ").replace(".", ",")
        out = [f"# Virtuální bot {self.version}", "", f"Stav k {stamp(s['seen'])} UTC. Běží od {stamp(s['start'])} UTC. Žádné skutečné pokyny ani klíče.", "",
               "| | |", "|---|---:|", f"| Hodnota účtu | {num(s['equity'])} USDT |", f"| Výsledek od začátku | {num((s['equity'] / capital - 1) * 100)} % |",
               f"| Největší propad | {num(down.max() * 100)} % |", f"| Držení BTC za stejnou dobu | {num((e.btc.iloc[-1] / s['btc'] - 1) * 100)} % |",
               f"| Obchodů | {s['trades']} |", f"| Poplatky | {num(-s['fees'])} USDT |", f"| Skluz proti středu knihy | {num(-s['slippage'])} USDT, průměr {num(slip)} bp |",
               f"| Financování | {num(s['funding'])} USDT |", f"| Model | čtvrtletí od {self.meta['quarter']} |", ""]
        if s["halted"]:
            out += [f"**Bot je zastavený ochranou účtu (propad {self.stop:.0%}).** Obnoví ho jen člověk.", ""]
        if pd.Timestamp(stamp(s["seen"])) >= pd.Timestamp(self.meta["quarter"]) + pd.DateOffset(months=3):
            out += ["**Model je starší než čtvrtletí.** Spusťte doučení podle BOT94.md.", ""]
        out += ["Test na nových datech začal spuštěním. Do nasbírání několika měsíců výsledků jde o pozorování, nikoli o důkaz výnosnosti.", "",
                "## Poslední dny", "", "| Den | Hodnota | Změna |", "|---|---:|---:|"]
        change = daily.pct_change().fillna(daily.iloc[0] / capital - 1)
        out += [f"| {d} | {num(v)} | {num(change[d] * 100)} % |" for d, v in daily.tail(14).items()]
        out += ["", "## Pozice", "", "| Kontrakt | Hodnota USDT | Otevřený výsledek |", "|---|---:|---:|"] + [f"| {a} | {num(v)} | {num(g)} |" for a, v, g in rows]
        (self.report / "stav.md").write_text("\n".join(out) + "\n", encoding="utf-8")


class Web(Bot):
    """Běžící bot v počítači navíc píše stránku do prohlížeče. Účty v cloudu ji nepotřebují."""

    def __init__(self, *a):
        super().__init__(*a)
        self.store = self.data / "coinbase.json"

    def write(self):
        super().write()
        portfolio.write(self, "Binance", "USDT", kontrola.check(self))


def stamp(ms):
    return pd.Timestamp(ms, unit="ms").strftime("%Y-%m-%d %H:%M")


def say(*parts):
    """Na obrazovku i do souboru. Pod pythonw obrazovka neexistuje."""
    text = " ".join(map(str, parts))
    print(text, flush=True)
    f = DATA / "bot.log"
    f.parent.mkdir(parents=True, exist_ok=True)
    if f.exists() and f.stat().st_size > 1_000_000:
        os.replace(f, DATA / "bot.old.log")
    with f.open("a", encoding="utf-8") as h:
        h.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")


@contextmanager
def lock(path):
    """Jediná běžící kopie. Zámek uvolní operační systém i po pádu."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a+b") as h:
        h.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(h.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(h, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        yield True


def main(make=Binance, version="94", kind=None, about=__doc__):
    a = argparse.ArgumentParser(description=about, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = a.add_mutually_exclusive_group(required=True)
    for k in ("once", "watch", "status", "resume"):
        g.add_argument("--" + k, action="store_true")
    a.add_argument("--every", type=int, default=300, help="sekundy mezi kontrolami")
    a = a.parse_args()
    if a.status:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(errors="replace")    # výpis přesměrovaný do souboru ve Windows nezná všechny znaky
        for f in (REPORT / "chyba.txt", REPORT / "stav.md", REPORT / "kontrola.md"):
            if f.exists():
                print(f.read_text(encoding="utf-8"))
        if not (REPORT / "stav.md").exists():
            print("Bot ještě neběžel.")
        return
    with lock(DATA / "lock") as mine:
        if not mine:
            print("Bot už běží.")
            return
        api, bot = make(), None                      # jedno spojení, aby po chybě nezmizela pauza po překročení limitu
        if a.resume:
            bot = (kind or Web)(api, DATA, REPORT, version)
            if not bot.s or not bot.s["halted"]:
                print("Bot není zastavený ochranou účtu.")
                return
            bot.s["halted"], bot.s["peak"] = False, bot.s["equity"]
            bot.save()
            print("Obnoveno, propad se počítá od", round(bot.s["equity"], 2), "USDT.")
            return
        while True:
            try:
                bot = bot or (kind or Web)(api, DATA, REPORT, version)
                if a.once and api.now() % HOUR < SETTLE:        # začátek hodiny patří platbám financování, obchoduje se až po nich
                    print(f"Čekám na {SETTLE // 60_000}. minutu této hodiny.", flush=True)
                while a.once and api.now() % HOUR < SETTLE:
                    time.sleep(5)
                s = bot.step()
                say(stamp(s["seen"]), "účet", round(s["equity"], 2), "pozic", len(s["units"]), "obchodů", s["trades"])
                (REPORT / "chyba.txt").unlink(missing_ok=True)
            except Exception as e:
                # Rozpracovaný průchod se zahodí a stav se načte z posledního úplného zápisu.
                say("chyba", type(e).__name__, e)
                REPORT.mkdir(parents=True, exist_ok=True)
                (REPORT / "chyba.txt").write_text(f"Poslední pokus {time.strftime('%Y-%m-%d %H:%M:%S')} skončil chybou {type(e).__name__}: {e}\n", encoding="utf-8")
                if a.once:
                    raise
                bot = None
            until = time.monotonic() + a.every
            while not a.once and not (DATA / "stop").exists() and time.monotonic() < until:
                time.sleep(2)
            if a.once or (DATA / "stop").exists():
                return


if __name__ == "__main__":
    main()
