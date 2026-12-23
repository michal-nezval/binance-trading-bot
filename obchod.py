"""Pokyny pro Kraken Futures podle rozhodnutí bota 97EU100C. Zatím jen nanečisto: na skutečnou burzu tento program nic poslat neumí.

    python obchod.py --nanecisto     vypíše pokyny, které by poslal (bez klíče s prázdným účtem, s klíčem podle skutečného)
    python obchod.py --klic          uloží klíč do úložiště systému Windows
    python obchod.py --kontrola      ověří klíč a účet, jen čte

Klíč stačí jen pro čtení. Do souborů, výpisů ani chyb se nikdy nezapisuje.
"""
import argparse, base64, csv, hashlib, hmac, json, os, re, time
from datetime import datetime, timedelta, timezone
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path
from urllib.parse import urlencode
import requests

ROOT = Path(__file__).resolve().parent
BOT, DATA = ROOT / "data" / "bot97EU100C", ROOT / "data" / "obchod97EU100C"
REAL = "https://futures.kraken.com"
UNLOCKED = re.compile(r"http://127\.0\.0\.1:\d+")    # kam se smí posílat pokyny: jen napodobenina burzy v testech
CAP = 100.0                     # nejvýš s kolika USD se obchoduje, i kdyby na účtu bylo víc
GROSS, SINGLE = 1.55, .16       # nejvyšší expozice a nejvyšší jednotlivý nový pokyn jako násobek obchodované částky
STOP = .20                      # ztráta z obchodované částky, při které se vše zavře
SILENCE = timedelta(hours=36)   # když bot tak dlouho nerozhodne, pozice se zavřou
TRIES = 6                       # kolikrát za den se zkusí nákup mince, kterou burza odmítá
BAND, FEE = .001, .0005
COLLAR, COLLARS = .01, (.01, .02, .05)   # nejhorší přijatelná cena proti referenční, při zavírání se postupně uvolňuje
MONEY = {"USD", "EUR", "GBP", "CHF", "USDC", "EURC", "USDG"}
SERVICE = "binance-trading-bot kraken futures"
TAG = "b97-"                    # začátek čísla každého pokynu bota, podle něj se v historii poznají jeho obchody
LATE, PAGES = timedelta(seconds=60), 10  # za jak dlouho už je obchod určitě v historii a kolik stránek historie se čte najednou
TROUBLE = (OSError, requests.RequestException, KeyError, TypeError, ValueError, AttributeError)
# Chyby, po kterých pokyn určitě neproběhl. Po každé jiné se čeká a rozhodne až nový stav burzy.
CERTAIN = {"authenticationError", "apiLimitExceeded", "insufficientAvailableFunds", "requiredArgumentMissing", "nonceBelowThreshold", "nonceDuplicate", "marketUnavailable", "accountInactive", "contractAccessForbidden"}


class Locked(RuntimeError):
    """Pokyn mířil na burzu, pro kterou není povolené obchodování."""


class Refused(RuntimeError):
    """Něco nesouhlasí a bez člověka se nepokračuje."""


def number(v, step=None, up=False):
    """Přesný zápis bez chyb plovoucí čárky, případně zaokrouhlený na krok burzy."""
    d = Decimal(repr(v)) if not isinstance(v, Decimal) else v
    if step is not None:
        k = Decimal(repr(step))
        d = (d / k).to_integral_value(ROUND_CEILING if up else ROUND_FLOOR) * k
    return d.normalize()


def text(d):
    return format(d, "f")


def moment(t):
    return datetime.fromisoformat(t.replace("Z", "+00:00"))


class Exchange:
    """Podepsaná spojení s Kraken Futures."""

    def __init__(self, key=None, secret=None, base=REAL):
        self.key, self.secret, self.base = key, secret, base.rstrip("/")
        self.http, self.last, self.shift = requests.Session(), 0, timedelta(0)

    def now(self):
        """Čas podle hodin burzy."""
        return datetime.now(timezone.utc) + self.shift

    def __repr__(self):
        return f"Exchange({self.base})"             # klíč se nesmí dostat do výpisu chyby

    def call(self, method, path, private=False, **query):
        data = urlencode({k: v for k, v in query.items() if v is not None})
        headers = {"User-Agent": "paper-bot"}
        if private:
            if not self.key:
                raise Refused("Chybí klíč, uložte ho příkazem --klic")
            self.last = max(self.last + 1, int(time.time() * 1000))
            digest = hashlib.sha256((data + str(self.last) + path.removeprefix("/derivatives")).encode()).digest()
            headers |= {"APIKey": self.key, "Nonce": str(self.last), "Authent": base64.b64encode(hmac.new(base64.b64decode(self.secret), digest, hashlib.sha512).digest()).decode()}
        # Přesměrování by podepsaný požadavek i s klíčem poslalo jinam.
        if method == "GET":
            r = self.http.get(self.base + path + ("?" + data if data else ""), headers=headers, timeout=15, allow_redirects=False)
        else:
            r = self.http.request(method, self.base + path, data=data, headers=headers | {"Content-Type": "application/x-www-form-urlencoded"}, timeout=15, allow_redirects=False)
        if r.is_redirect:
            raise OSError(f"Kraken přesměroval {path}")
        try:
            x = r.json()
        except ValueError:
            raise OSError(f"Kraken odpověděl {r.status_code} bez dat: {path}") from None
        if x.get("serverTime"):
            self.shift = moment(x["serverTime"]) - datetime.now(timezone.utc)
        if r.status_code >= 400 or x.get("result") == "error":
            error, more = str(x.get("error") or ""), "; ".join(f"{e.get('code')} {e.get('message')}" if isinstance(e, dict) else str(e) for e in x.get("errors") or [])
            what = f"{path}: {error or x.get('message') or r.status_code}" + (f" ({more})" if more else "")
            sure = error in CERTAIN or error.startswith("invalid") or r.status_code in (400, 401, 403, 404, 429)
            if r.status_code >= 500 or method != "GET" and not sure:
                raise OSError("Kraken neodpověděl jednoznačně " + what)
            raise Refused("Kraken odmítl " + what)
        return x

    def get(self, name, private=False, **query):
        return self.call("GET", "/derivatives/api/v3/" + name, private, **query)

    # Čtení ---------------------------------------------------------------------------------------------------------
    def instruments(self):
        return {i["symbol"]: dict(lot=10.0 ** -i["contractValueTradePrecision"], tick=float(i["tickSize"])) for i in self.get("instruments")["instruments"]
                if i["symbol"].startswith("PF_")}

    def market(self):
        """{kontrakt: (referenční cena, dá se teď obchodovat tržně)}"""
        return {i["symbol"]: (float(i["markPrice"]), not (i.get("suspended") or i.get("postOnly"))) for i in self.get("tickers")["tickers"] if i.get("markPrice")}

    def permissions(self):
        return self.call("GET", "/api/auth/v1/api-keys/v3/check", True)["permissions"]

    def currencies(self):
        """Měny, ve kterých burza vyplácí zisk. Jiná než USD by rozbila účetnictví financování."""
        x = self.get("pnlpreferences", True)
        return {x["accountWidePnlCurrency"].upper()} | {i["pnlCurrency"].upper() for i in x["preferences"]}

    def wallet(self):
        """Hodnota účtu v USD, podíl zajištění, který není v penězích, jeho názvy a blokovaná záloha."""
        x = self.get("accounts", True)["accounts"]["flex"]
        other = {k: float(v.get("value") or 0) for k, v in x["currencies"].items() if k.upper() not in MONEY and float(v.get("value") or 0) > 0}
        return float(x["portfolioValue"]), sum(other.values()) / max(float(x["balanceValue"]), 1e-9), sorted(other), float(x.get("initialMargin") or 0)

    def positions(self):
        """{kontrakt: (počet mincí, short záporně; vstupní cena; nevypořádané financování v USD)}"""
        return {p["symbol"]: (float(p["size"]) * (1 if p["side"] == "long" else -1), float(p.get("price") or 0), float(p.get("unrealizedFunding") or 0))
                for p in self.get("openpositions", True)["openPositions"] if float(p["size"])}

    def fills(self, since):
        """Vlastní obchody od `since` podle čísla pokynu, prodej záporně. None, když historie teď nejde přečíst."""
        out, before = {}, None
        try:
            for _ in range(PAGES):                                                      # od nejnovějších, po stovkách
                rows = self.get("fills", True, lastFillTime=before)["fills"]
                new = {str(f["fill_id"]): dict(uid=str(f["fill_id"]), id=f.get("cliOrdId") or "", symbol=f["symbol"], amount=float(f["size"]) * (1 if f["side"] == "buy" else -1), price=float(f["price"]), at=moment(f["fillTime"]))
                       for f in rows if str(f["fill_id"]) not in out}
                out |= new
                oldest = min((moment(f["fillTime"]) for f in rows), default=since)
                if len(rows) < 100 or oldest < since:
                    break
                before = (oldest + timedelta(milliseconds=1 if new else 0)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        except (*TROUBLE, Refused):
            return None
        return [f for f in out.values() if f["at"] >= since]

    def journal(self, last, since):
        """Účetní deník burzy po záznamu číslo `last`, na začátku od času `since` v ms. Vrací (záznamy, nové poslední číslo, je to všechno).

        Obchod má v deníku dva řádky, jeden za peníze a druhý za pozici. Spojí se podle čísla provedení, aby se financování nepočítalo dvakrát."""
        rows, whole = [], False
        for _ in range(PAGES):
            part = self.call("GET", "/api/history/v3/account-log", True, sort="asc", count=1000, **({"from": last + 1} if last else {"since": since}))["logs"]
            rows, last = rows + part, max([last] + [int(r["id"]) for r in part])
            if len(part) < 1000:
                whole = True
                break
        out = {}
        for r in rows:
            name = next((str(r[k]).upper() for k in ("contract", "asset") if str(r.get(k)).upper().startswith("PF_")), "")
            x = out.setdefault(r.get("execution") or name and (r["date"], name, r["info"]) or int(r["id"]), dict(symbol="", funding=0.0, price=0.0, fee=0.0, info=r["info"]))
            if name and not x["symbol"]:
                x["info"] = r["info"]                                                   # k obchodu může patřit i řádek o převodu měny
            x["symbol"] = x["symbol"] or name
            x["funding"] = x["funding"] or float(r.get("realized_funding") or 0)
            x["price"] = x["price"] or float(r.get("trade_price") or r.get("mark_price") or 0)
            x["fee"] = x["fee"] or float(r.get("liquidation_fee") or 0)
            if r["info"] == "interest payment" and str(r.get("asset")).upper() == "USD":
                x["funding"] = float(r["new_balance"]) - float(r["old_balance"])        # úrok ze ztráty nekryté dolary
        return list(out.values()), last, whole

    # Zápis ---------------------------------------------------------------------------------------------------------
    def send(self, order):
        """Jediné místo, odkud může odejít pokyn. Vrací (stav, provedené množství, průměrná cena)."""
        if not UNLOCKED.fullmatch(self.base):
            raise Locked("Skutečné obchodování není povolené, pokyn se neodeslal")
        limit = self.now() + timedelta(seconds=5)          # opožděný pokyn burza zahodí
        x = self.call("POST", "/derivatives/api/v3/sendorder", True, orderType="ioc", symbol=order["symbol"], side=order["side"], size=order["size"], limitPrice=order["limit"],
                      cliOrdId=order["id"], reduceOnly="true" if order["reduce"] else "false", processBefore=limit.isoformat(timespec="milliseconds").replace("+00:00", "Z"))
        try:
            fills = [(float(i["amount"]), float(i["price"])) for i in x["sendStatus"].get("orderEvents") or [] if i.get("type") == "EXECUTION"]
            done = sum(a for a, _ in fills)
            return x["sendStatus"]["status"], done, sum(a * p for a, p in fills) / done if done else 0.0
        except (KeyError, TypeError, ValueError, AttributeError):
            raise OSError("Nečekaná odpověď na pokyn") from None                         # mohl se provést, rozhodne nový stav burzy


# Plán ---------------------------------------------------------------------------------------------------------------
def whole(weights, base, held, market, listed, risk):
    """Cílové počty mincí v celých kusech, u kterých se chyby zaokrouhlení vyrovnávají (pokus 128). Bez údajů o riziku {} a zaokrouhluje se dolů."""
    names = sorted(s for s in set(weights) | set(held) if s in listed and market.get(s, (0,))[0] > 0)
    if not risk or not names or not any(weights.values()):
        return {}
    import numpy as np
    import kusy128
    of = lambda f: np.array([f(s) for s in names], float)
    price, lot = of(lambda s: market[s][0]), of(lambda s: listed[s]["lot"])
    want = of(lambda s: weights.get(s, 0.0)) * base / price
    x = kusy128.balance(want, of(lambda s: held.get(s, 0.0)), price, lot, *(of(lambda s: risk.get(s, (1.0, 1.0, .001))[k]) for k in range(3)), base)
    x = np.where(np.abs(x) * price > SINGLE * base, np.trunc(want / lot) * lot, x)      # jeden drahý kus nesmí přes mez zablokovat celý plán
    return dict(zip(names, map(float, x)))


def plan(weights, base, held, market, listed, tag, collar=COLLAR, units=()):
    """Pokyny, které převedou držené pozice na cílové váhy, případně na celé kusy `units`. Nejdřív zmenšení pozic, potom zvětšení."""
    gross = sum(map(abs, weights.values()))
    if gross > GROSS:
        raise Refused(f"Cílová expozice {gross:.2f} je nad povolenou mezí {GROSS}")
    orders = []
    for s in sorted(set(weights) | set(held)):
        have, (price, active) = held.get(s, 0.0), market.get(s, (0.0, False))
        if s not in listed or not active or price <= 0:
            continue                                                                    # pozastavený kontrakt počká, zrušený vypořádá burza
        lot, tick = listed[s]["lot"], listed[s]["tick"]
        want = units[s] if s in units else weights.get(s, 0.0) * base / price
        change = want - have
        closing = want == 0
        size = number(abs(have)) if closing else number(round(abs(change) / lot) * Decimal(repr(lot))) if s in units else number(abs(change), lot)
        if size <= 0 or not closing and float(size) * price < BAND * base:
            continue
        side, buy, all_ = ("buy", True, number(abs(have))) if change > 0 else ("sell", False, number(abs(have)))
        part = [(size, have * change < 0)]
        if have * change < 0 and size > all_:                                           # obrat pozice: nejdřív zavřít, potom otevřít
            part = [(all_, True), (number(size - all_, lot), False)]
        for i, (q, reduce) in enumerate(part):
            value = float(q) * price
            if q <= 0:
                continue
            if not reduce and value > SINGLE * base:                                    # zavírání nesmí omezit nic
                raise Refused(f"Pokyn {s} za {value:.2f} USD je nad mezí jednoho pokynu")
            limit = number(price * (1 + collar if buy else 1 - collar), tick, up=not buy)
            orders.append(dict(id=f"{tag}-{s[3:-3]}-{i}", symbol=s, side=side, size=text(q), limit=text(limit), reduce=reduce, value=round(value, 4)))
    return sorted(orders, key=lambda o: (not o["reduce"], o["symbol"]))


def translate(weights, names):
    """Váhy z názvů kontraktů Binance na kontrakty Krakenu. Váha je podíl účtu, násobek mincí v kontraktu tedy nevadí."""
    out = {}
    for s, w in weights.items():
        if s not in names:
            raise Refused(f"Chybí převod názvu {s}")
        if names[s] in out:
            raise Refused(f"Dva kontrakty míří na {names[s]}")
        out[names[s]] = float(w)
    return out


def risks(folder, now):
    """Kolísání, citlivost na trh a náklady jednotlivých mincí z dnešního rozhodnutí. Starší rozhodnutí je nemají."""
    folder = Path(folder)
    try:
        x, names = (json.loads((folder / f).read_text(encoding="utf-8")) for f in (f"decisions/{now:%Y-%m-%d}.json", "kontrakty.json"))
        return {names[s]: [float(v) for v in r] for s, r in x.get("risk", {}).items() if s in names and len(r) == 3}
    except (OSError, ValueError, TypeError):
        return {}


def wanted(folder, now, memory=None):
    """Co chce virtuální bot: váhy, {} = zavřít vše, None = zatím držet. K tomu důvod. `memory` je stav obchodníka."""
    folder, memory, today = Path(folder), {} if memory is None else memory, f"{now:%Y-%m-%d}"
    read = lambda f: json.loads(f.read_text(encoding="utf-8"))
    try:
        if (folder / "state.json").exists() and read(folder / "state.json").get("halted"):
            memory["paper"] = today                                                     # po obnovení v tentýž den už virtuální bot nic nedrží
            return {}, "virtuální bot je zastavený ochranou účtu"
    except (OSError, ValueError):
        return None, "stav virtuálního bota teď nejde přečíst"
    days = [d for d in sorted(f.stem for f in (folder / "decisions").glob("????-??-??.json")) if d <= today]
    if days:
        last = datetime.fromisoformat(days[-1]).replace(tzinfo=timezone.utc)
        try:                                                                            # ticho se měří od skutečného rozhodnutí, ne od půlnoci
            last = max(last, datetime.fromtimestamp(read(folder / "decisions" / f"{days[-1]}.json")["time"] / 1000, timezone.utc))
        except (OSError, ValueError, KeyError):
            pass
        memory.pop("alone", None)
    else:
        last = datetime.fromisoformat(memory.setdefault("alone", now.isoformat()))      # bez jediného rozhodnutí běží lhůta od prvního zjištění
    if days and days[-1] == today and memory.get("paper") != today:
        x = read(folder / "decisions" / f"{today}.json")
        if x["day"][:10] != today:
            raise Refused("Datum rozhodnutí nesouhlasí")
        return translate(x["weights"], read(folder / "kontrakty.json")), "denní rozhodnutí"
    if now - last > SILENCE:
        return {}, f"bot se od {last:%Y-%m-%d %H:%M} UTC neozval"
    return None, "dnešní rozhodnutí zatím není"


class View:
    """Stav burzy v jednom okamžiku. own jsou pozice, které otevřel bot, foreign všechno ostatní."""
    asked = fills = None


class Trader:
    """Jeden průchod: ochrana před ztrátou, kontroly, plán, pokyny a porovnání se skutečným stavem burzy."""

    def __init__(self, exchange, data=DATA, bot=BOT, cap=CAP, pause=.25, patience=7.0):
        self.x, self.data, self.bot, self.cap, self.pause, self.patience = exchange, Path(data), Path(bot), cap, pause, patience
        self.data.mkdir(parents=True, exist_ok=True)
        self.file, self.s, self.listed = self.data / "stav.json", None, None

    # Stav na disku -------------------------------------------------------------------------------------------------
    def load(self):
        """Vlastní účetnictví nezávislé na vkladech, výběrech a kurzu eura.

        own, cash: pozice a hotovost bota. mine: meze, ve kterých jeho pozice může být. open: odeslané pokyny, které ještě nejsou zaúčtované.
        soft: změny zaúčtované zatím odhadem ceny. used: už započítané obchody jiných. funding: vypořádané financování podle deníku burzy do záznamu log, share: podíl bota na pozici.
        accrued: dosud nevypořádané financování. guess: součet financování z průběžných čtení, mark: jeho část, kterou už potvrdil deník."""
        for f in (self.file, self.file.with_suffix(".bak")):
            if f.exists():
                try:
                    self.s = self.empty() | json.loads(f.read_text(encoding="utf-8"))
                    return
                except ValueError:
                    continue
        if self.file.exists():
            raise Refused("Stav obchodníka nejde přečíst ani ze zálohy")
        self.s = self.empty()

    @staticmethod
    def empty():
        return dict(mine={}, own={}, other={}, sure={}, cash=0.0, open={}, soft={}, used={}, funding=0.0, log=0, since=None, share={}, accrued={}, guess=0.0, mark=0.0, hour=None, seen=None, last={},
                    peak=0.0, halted=False, tries=0, pending=[], bad={})

    def save(self):
        tmp = self.file.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as h:
            h.write(json.dumps(self.s, indent=1))
            h.flush()
            os.fsync(h.fileno())
        if self.file.exists():
            os.replace(self.file, self.file.with_suffix(".bak"))
        os.replace(tmp, self.file)

    def log(self, row=None):
        """Zápis do tabulky. Zamčený soubor (třeba otevřený v Excelu) nesmí zastavit pokyny, řádky počkají ve stavu."""
        self.s["pending"] += [row] if row else []
        if not self.s["pending"]:
            return
        f = self.data / "pokyny.csv"
        try:
            new = not f.exists()
            with f.open("a", newline="", encoding="utf-8") as h:
                w = csv.DictWriter(h, list(self.s["pending"][0]))
                if new:
                    w.writeheader()
                w.writerows(self.s["pending"])
            self.s["pending"] = []
        except OSError:
            pass

    # Účetnictví ----------------------------------------------------------------------------------------------------
    def book(self, s, amount, price, sign=1, paid=True):
        """Změna vlastní pozice o `amount` mincí za `price`. Se `sign=-1` vezme dřívější zápis zpět. `paid` = burza při ní vypořádala financování."""
        self.s["cash"] -= sign * (amount * price + abs(amount) * price * FEE)
        self.s["own"][s] = round(self.s["own"].get(s, 0.0) + sign * amount, 12)
        if paid:
            self.s["guess"] += self.s["accrued"].pop(s, 0.0)

    def history(self, v):
        """Obchody z historie burzy. Čtou se jen když je potřeba a nejvýš jednou za čtení stavu."""
        if not v.asked:
            v.asked, v.fills = True, self.x.fills(v.since)
        return v.fills

    def settle(self, v):
        """Pokyny bez odpovědi dohledá v historii burzy podle čísla a zaúčtuje za skutečnou cenu."""
        for s, (amount, price, *_) in self.s["soft"].items():                           # odhady z minula se vezmou zpět a určí se znovu
            self.book(s, amount, price, -1, False)
        times = [q["at"] for q in self.s["open"].values()] + [x[2] for x in self.s["soft"].values()] + [self.s["seen"] or v.at.isoformat()]
        v.since = min(map(moment, times)) - timedelta(seconds=2)
        self.s["used"] = {k: t for k, t in self.s["used"].items() if moment(t) >= v.since}
        v.start = {}
        if not self.s["open"] or self.history(v) is None:
            return
        for key, q in list(self.s["open"].items()):
            s, seen = q["symbol"], moment(self.s["seen"] or q["at"])
            found = [f for f in v.fills if f["id"] == key]
            for f in found:
                if f["uid"] not in self.s["used"]:
                    self.book(s, f["amount"], f["price"])
                    self.s["used"][f["uid"]] = f["at"].isoformat()
            v.start[s] = min(v.start.get(s, q["at"]), q["at"], key=moment)
        for s in v.start:
            seen, own = moment(self.s["seen"] or v.start[s]), self.s["own"].get(s, 0.0)
            manual = sum(f["amount"] for f in v.fills if f["symbol"] == s and not f["id"].startswith(TAG) and f["uid"] not in self.s["used"] and f["at"] >= seen)
            whole = abs(v.held.get(s, (0.0,))[0] - self.s["other"].get(s, 0.0) - manual - own) <= 1e-9 * max(1.0, abs(own) + abs(manual))
            if whole:                                                                   # historie vysvětluje celou pozici, přesně víme, kolik je bota
                self.s["mine"][s] = [own, own]
            for key, q in list(self.s["open"].items()):
                if q["symbol"] == s and (v.at - moment(q["at"]) > LATE or whole and any(f["id"] == key for f in v.fills)):
                    del self.s["open"][key]

    def explain(self, v, prices):
        """Zbylý rozdíl proti burze: zásah zvenčí, likvidace nebo zrušený kontrakt. Bez známé ceny se zapíše odhad a příště se upřesní."""
        soft = {}
        for s in set(self.s["own"]) | set(v.own):
            rest = v.own.get(s, 0.0) - self.s["own"].get(s, 0.0)
            if abs(rest) <= 1e-9 * max(1.0, abs(v.own.get(s, 0.0))):
                continue
            _, price, since, noticed = self.s["soft"].get(s) or (0, self.s["last"].get(s, 0.0), self.s["seen"] or v.at.isoformat(), v.at.isoformat())
            since = min(since, v.start.get(s, since), key=moment)                       # nezaúčtovaný pokyn mohl dřívější zásah zakrýt
            deals = [f for f in self.history(v) or [] if f["symbol"] == s and not f["id"].startswith(TAG) and f["at"] >= moment(since) - timedelta(seconds=2) and f["uid"] not in self.s["used"]]
            if abs(sum(f["amount"] for f in deals) - rest) > 1e-9 * max(1.0, abs(rest)):
                deals = [f for f in deals if f["amount"] * rest > 0]                    # část patří ruční pozici, vezme se cena obchodů ve správném směru
            total = sum(f["amount"] for f in deals)
            if deals and abs(total) < abs(rest) * (1 - 1e-9) and v.at - moment(noticed) <= LATE:    # část provedení v historii ještě není
                price = sum(f["amount"] * f["price"] for f in deals) / total
                soft[s] = [rest, price, since, noticed]
            elif deals:
                self.s["used"] |= {f["uid"]: f["at"].isoformat() for f in deals}
                total = sum(f["amount"] for f in deals)
                price = sum(f["amount"] * f["price"] for f in deals) / total
                if abs(total - rest) <= 1e-9 * max(1.0, abs(rest)):                     # přesně sedí i poplatky z každého obchodu zvlášť
                    for f in deals[1:]:
                        self.book(s, f["amount"], f["price"])
                    rest, price = deals[0]["amount"], deals[0]["price"]
            elif prices.get(s):
                price = prices[s]
            elif v.fills is None or v.at - moment(noticed) <= LATE:
                soft[s] = [rest, price, since, noticed]
            self.book(s, rest, price, paid=s not in self.s["soft"])
        self.s["soft"] = soft

    def ledger(self, v):
        """Skutečně vypořádané financování z deníku burzy. Vrací (deník je přečtený celý, ceny likvidací a vypořádaných kontraktů)."""
        self.s["since"] = self.s["since"] or int(v.at.timestamp() * 1000)
        try:
            rows, self.s["log"], whole = self.x.journal(self.s["log"], self.s["since"])
        except (*TROUBLE, Refused):
            return False, {}                                                            # do příště platí průběžný odhad
        worth = {s: abs(size) * self.s["last"].get(s, entry) for s, (size, entry, _) in v.held.items()}
        whose = {"": sum(worth[s] * v.part[s] for s in worth) / (sum(worth.values()) or 1) if worth else 1.0}   # úrok se dělí podle velikosti pozic
        booked = sum((r["funding"] - r["fee"]) * self.s["share"].get(r["symbol"], (v.part | whose).get(r["symbol"], 0.0)) for r in rows)
        self.s["funding"] += booked
        self.s["mark"] += 0.0 if whole else booked                                      # nedočtený deník se nesmí sečíst s odhadem za tutéž dobu
        return whole, {r["symbol"]: r["price"] for r in rows if r["price"] and r["info"] != "funding rate change" and r["info"] != "futures trade"}

    def read(self, books=False):
        """Načte burzu a srovná s ní účetnictví. Nic neodmítá, aby ochrana fungovala i při potížích. `books` = přečíst i deník burzy."""
        v = View()
        v.worth, v.share, v.other, v.margin = self.x.wallet()
        v.at = self.x.now()                                                             # až po první odpovědi, předtím by to byl čas počítače
        for _ in range(1 + int(self.patience)):                                         # seznam pozic se může za právě provedeným pokynem opozdit
            v.held = self.x.positions()
            if all(abs(v.held.get(s, (0.0,))[0] - q) <= 1e-9 * max(1.0, abs(q)) for s, q in self.s["sure"].items()):
                break
            time.sleep(min(1, self.patience))
        self.s["sure"], v.market = {}, self.x.market()
        if not v.held and self.s["own"] and v.margin > 0:
            raise OSError("Kraken vrátil prázdný seznam pozic, i když drží zajištění")
        hour = int(self.x.now().timestamp() // 3600)
        if hour != self.s["hour"]:                                                      # Kraken financování každou hodinu vypořádá a počítá znovu od nuly
            self.s["guess"] += sum(self.s["accrued"].values())
            self.s["accrued"], self.s["hour"] = {}, hour
        self.settle(v)
        self.s["last"] |= {s: p for s, (p, _) in v.market.items() if s in v.held or s in self.s["own"]}
        v.own, v.foreign, v.complete = {}, [], False
        for s, (size, entry, _) in v.held.items():
            low, high = self.s["mine"].get(s, (0.0, 0.0))
            low, high = min(low, 0.0), max(high, 0.0)                                   # pozice zmenšená zvenčí je pořád bota, opačná už ne
            mine = min(max(size, low), high)
            if abs(size - mine) > 1e-9 * max(1.0, abs(size)):
                v.foreign.append(s)
            else:
                mine = size                                                             # přesné číslo z burzy bez zbytků po sčítání
            if mine:
                v.own[s] = mine
                self.s["last"].setdefault(s, entry)
        v.part = {s: v.own.get(s, 0.0) / size for s, (size, _, _) in v.held.items()}    # na jedné minci může být i ruční pozice
        whole, prices = self.ledger(v) if books else (False, {})
        self.explain(v, prices)
        self.s["share"] = v.part if whole else self.s["share"] | v.part
        self.s["accrued"] = {s: v.held[s][2] * v.part[s] for s in v.own}
        if whole:
            self.s["mark"] = self.s["guess"]
        known = self.s["other"]
        mine, self.s["other"] = {s: [q, q] for s, q in v.own.items()}, {s: size - v.own.get(s, 0.0) for s, (size, _, _) in v.held.items() if s in v.foreign}
        for q in self.s["open"].values():                                               # dokud není pokyn zaúčtovaný, meze se nezužují
            s, x = q["symbol"], v.own.get(q["symbol"], 0.0)
            if s in known:
                self.s["other"][s] = known[s]
            low, high = self.s["mine"].get(s, (x, x))
            mine[s] = [min(low, x), max(high, x)]
        self.s["own"], self.s["mine"], self.s["seen"] = dict(v.own), mine, v.at.isoformat()
        v.funding = self.s["funding"] + self.s["guess"] - self.s["mark"] + sum(self.s["accrued"].values())
        v.result = self.s["cash"] + v.funding + sum(q * self.s["last"][s] for s, q in v.own.items())
        v.gross = sum(abs(size) * (v.market.get(s, (0,))[0] or self.s["last"].get(s) or entry) for s, (size, entry, _) in v.held.items())
        v.base = min(v.worth, self.cap)
        self.save()
        return v

    def guard(self, v):
        """Ochrana před ztrátou z vlastního výsledku bota. Vklady, výběry ani kurz eura ji nespustí."""
        self.s["peak"] = max(self.s["peak"], v.result)
        reference = max(min(self.cap, v.worth - v.result + self.s["peak"]), 0.0)        # obchodovaná částka v době nejlepšího výsledku
        if v.result < self.s["peak"] - STOP * reference:
            self.s["halted"] = True
        self.save()
        return self.s["halted"]

    def permit(self, v):
        """Podmínky pro nové obchody. Na zavírání vlastních pozic se nevztahují."""
        p = self.x.permissions()
        if p.get("transfer") != "NO_ACCESS":
            raise Refused("Klíč smí převádět peníze. Vytvořte nový, který to nemá povolené")
        if p.get("general") != "FULL_ACCESS":
            raise Refused("Klíč nesmí obchodovat")
        other = self.x.currencies() - {"USD"}
        if other:
            raise Refused("Zisk se na burze vyplácí v jiné měně než USD: " + ", ".join(sorted(other)))
        self.clean(v)

    def clean(self, v):
        if v.share > .02:
            raise Refused("Na účtu futures jsou kryptoměny jako zajištění (" + ", ".join(v.other) + ")")
        if v.foreign:
            raise Refused("Na účtu jsou pozice, které neotevřel bot: " + ", ".join(sorted(v.foreign)))
        if v.base < 5:
            raise Refused(f"Na účtu je jen {v.worth:.2f} USD")

    # Pokyny --------------------------------------------------------------------------------------------------------
    def execute(self, orders):
        """Pošle pokyny po jednom. Nejistý výsledek se nikdy neopakuje naslepo. Vrací (počet nejistých, poslední odmítnutí, provedeno)."""
        unsure, refused, filled = 0, None, 0
        for o in orders:
            if unsure > 2 and not o["reduce"]:                                          # jedna porouchaná mince nesmí zablokovat ostatní
                break
            s, sign = o["symbol"], 1 if o["side"] == "buy" else -1
            have = self.s["own"].get(s, 0.0)
            after = have + sign * float(o["size"])
            low, high = self.s["mine"].get(s, (have, have))
            self.s["mine"][s] = [min(low, have, after), max(high, have, after)]         # zapsat dřív, než pokyn odejde
            self.s["open"][o["id"]] = dict(symbol=s, at=self.x.now().isoformat())
            self.s["share"].setdefault(s, 1.0)
            self.save()
            sure = True
            try:
                status, done, price = self.x.send(o)
                if done:
                    self.book(s, sign * done, price)
                    del self.s["open"][o["id"]]
                    self.s["sure"][s] = round(self.s["own"][s] + self.s["other"].get(s, 0.0), 12)
                    filled += 1
                    if low == high:
                        self.s["mine"][s] = [self.s["own"][s]] * 2
                    self.save()
                elif status not in ("placed", "filled", "partiallyFilled"):
                    refused = status
                    self.s["bad"][s] = self.s["bad"].get(s, 0) + 1
                else:                                                                   # přijato, ale bez zprávy o provedení
                    status, unsure, sure = status + " bez provedení", unsure + 1, False
            except (OSError, requests.RequestException) as e:
                status, done, price, unsure, sure = f"nejisté: {type(e).__name__}", 0.0, 0.0, unsure + 1, False
                refused = refused or status
                self.s["bad"][s] = self.s["bad"].get(s, 0) + 1
            except Refused as e:
                status, done, price = str(e)[:160], 0.0, 0.0
                refused = status
                self.s["bad"][s] = self.s["bad"].get(s, 0) + 1
                if "apiLimitExceeded" in status:
                    time.sleep(self.patience)
            if sure:
                self.s["open"].pop(o["id"], None)
            if sure and low == high:                                                    # jasný výsledek: meze se zúží na skutečně provedené množství
                self.s["mine"][s] = [self.s["own"].get(s, 0.0)] * 2
            self.log(dict(time=f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}", **{k: o[k] for k in ("id", "symbol", "side", "size", "limit", "reduce", "value")}, status=status, filled=done, price=price))
            time.sleep(self.pause)
        if unsure:
            time.sleep(self.patience)                                                   # déle, než platí processBefore
        self.save()
        return unsure, refused, filled

    def reach(self, weights, now, v, only=False):
        """Dovede účet k cílovým vahám. Každé kolo vychází z čerstvých cen a skutečných pozic. `only` = jen zmenšovat."""
        self.listed = self.listed or self.x.instruments()
        refused, filled, sent = None, 0, 0
        units = whole(weights, v.base, v.own, v.market, self.listed, risks(self.bot, now) if weights else {})     # jednou, další kola jen dokončují
        for k in range(len(COLLARS) + 1):
            self.s["tries"] += 1
            orders = plan(weights, v.base, v.own, v.market, self.listed, f"{TAG}{now:%y%m%d%H%M}-{self.s['tries']}", COLLAR if weights else COLLARS[min(k, len(COLLARS) - 1)], units)
            orders = [o for o in orders if o["reduce"] or not only and self.s["bad"].get(o["symbol"], 0) < TRIES]
            unclear = {q["symbol"] for q in self.s["open"].values()} & set(self.s["other"])   # neví se, kolik z pozice je bota
            orders = [o for o in orders if o["symbol"] not in unclear]
            if not orders:
                refused, v.complete = None, True
                break
            if k == len(COLLARS):                                                       # poslední plán jen zjišťuje, jestli něco zbylo
                break
            unsure = 0
            for smaller in (True, False):                                               # nejdřív uvolnit expozici, potom přidávat
                part = [o for o in orders if o["reduce"] is smaller]
                if not smaller:
                    room, part, more = GROSS * v.base - v.gross, [], part
                    for o in more:
                        if o["value"] <= room and o["symbol"] not in v.foreign:
                            room -= o["value"]
                            part.append(o)
                if part and unsure < 3:
                    unsure, why, count = self.execute(part)
                    refused, filled, sent = why or refused, filled + count, sent + len(part)
                    v = self.read()
        if not weights and v.own:
            raise Refused("Zůstaly otevřené pozice bota: " + ", ".join(sorted(v.own)) + (f". Poslední odmítnutí: {refused}" if refused else ""))
        if refused:
            raise Refused(f"Neprošel žádný pokyn: {refused}" if sent and not filled else f"Část pokynů neprošla: {refused}")
        return v

    def run(self, now=None, close=False):
        """Celý průchod. Ochrana běží vždy první, i když chybí rozhodnutí nebo na účtu něco nesouhlasí."""
        from bot94 import lock
        now = now or datetime.now(timezone.utc)
        with lock(self.data / "lock") as free:
            if not free:
                raise Refused("Obchodník už běží")
            self.load()
            self.log()
            if self.s["open"]:                                                          # program spadl, pokyn může být ještě na cestě
                time.sleep(self.patience)
            v = self.read(True)
            if close:
                self.s["halted"] = True
                self.save()
            if self.guard(v):
                weights = {}
            else:
                weights, _ = wanted(self.bot, now, self.s)
            today = f"{now:%Y-%m-%d}"
            if self.s.get("counted") != today:
                self.s["counted"], self.s["bad"] = today, {}
            self.save()
            if weights is None or weights and self.s.get("done") == today:              # denní obměna proběhne jednou, ochrana v každém průchodu
                return v
            if weights:
                try:
                    self.permit(v)
                except Refused as e:
                    try:
                        self.reach(weights, now, v, only=True)                          # zmenšit pozice se smí i s překážkou na účtu
                    except Refused as more:
                        raise Refused(f"{e}. {more}") from None
                    raise
            v = self.reach(weights, now, v)
            self.s["done"] = today if weights and v.complete else None
            self.save()
            return v

    def resume(self):
        """Obnoví obchodování po ochraně. Ztráta se začne počítat od současného výsledku."""
        from bot94 import lock
        with lock(self.data / "lock") as free:
            if not free:
                raise Refused("Obchodník už běží")
            self.load()
            v = self.read(True)
            self.s["halted"], self.s["peak"] = False, v.result
            self.save()


# Příkazy ------------------------------------------------------------------------------------------------------------
def stored():
    try:
        import keyring
    except ImportError:
        return None, None
    return keyring.get_password(SERVICE, "key"), keyring.get_password(SERVICE, "secret")


def dry(trader, now):
    """Co by průchod poslal. Nic neposílá a stav obchodníka nemění."""
    x, notes = trader.x, []
    trader.load()
    trader.save = lambda: None
    if x.key:
        v = trader.read(True)
        halted = trader.guard(v)
        try:
            trader.clean(v)
        except Refused as e:
            notes.append(f"Nové obchody by se odmítly: {e}.")
    else:
        v, halted = View(), False
        v.worth, v.base, v.own, v.market = trader.cap, trader.cap, {}, x.market()
    weights, why = ({}, "ochrana před ztrátou") if halted else wanted(trader.bot, now, trader.s)
    if weights is None:
        return v, [], notes + [f"Nic by se neposlalo: {why}."]
    listed = x.instruments()
    units = whole(weights, v.base, v.own, v.market, listed, risks(trader.bot, now) if weights else {})
    return v, plan(weights, v.base, v.own, v.market, listed, f"{TAG}{now:%y%m%d%H%M}-0", units=units), notes + ([] if weights else [f"Vše by se zavřelo: {why}."])


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = a.add_mutually_exclusive_group(required=True)
    for k in ("nanecisto", "klic", "kontrola"):
        g.add_argument("--" + k, action="store_true")
    a = a.parse_args()
    if a.klic:
        import getpass, keyring
        key, secret = getpass.getpass("Veřejná část klíče (nevypisuje se): ").strip(), getpass.getpass("Soukromá část klíče (nevypisuje se): ").strip()
        try:
            base64.b64decode(secret, validate=True)
        except ValueError:
            raise SystemExit("Soukromá část klíče není celá, nic se neuložilo.") from None
        p = Exchange(key, secret).permissions()
        if p.get("transfer") != "NO_ACCESS":
            raise SystemExit("Klíč smí převádět peníze, proto se neuložil. Vytvořte jiný, který to nemá povolené.")
        keyring.set_password(SERVICE, "key", key)
        keyring.set_password(SERVICE, "secret", secret)
        print("Klíč je uložený v úložišti systému. Obecný přístup:", p.get("general"))
        return
    trader, now = Trader(Exchange(*stored())), datetime.now(timezone.utc)
    if a.kontrola:
        print("Přístup klíče:", trader.x.permissions())
    v, orders, notes = dry(trader, now)
    print(f"Účet {v.worth:.2f} USD, obchodovaná částka {v.base:.2f} USD, vlastních pozic {len(v.own)}. Nic se neposílá.", *notes, sep="\n")
    if a.kontrola:
        if trader.x.key:
            print(f"Vlastní výsledek bota {v.result:+.2f} USD. Financování {trader.s['funding']:+.4f} USD podle deníku burzy, {trader.s['guess']:+.4f} USD podle průběžných čtení. Čísla mají být podobná.")
        return
    print(f"Pokynů {len(orders)} za {sum(o['value'] for o in orders):.2f} USD:")
    for o in orders:
        print(f"{'nákup ' if o['side'] == 'buy' else 'prodej'} {o['symbol'][3:-3]:10s} {o['size']:>12s} nejhůř za {o['limit']:>12s}  {o['value']:8.2f} USD{'  zmenšuje pozici' if o['reduce'] else ''}")


if __name__ == "__main__":
    main()
