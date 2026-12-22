"""Pokyny pro Kraken Futures podle rozhodnutí bota 97EU100. Zatím jen nanečisto: na skutečnou burzu tento program nic poslat neumí.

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
BOT, DATA = ROOT / "data" / "bot97EU100", ROOT / "data" / "obchod97EU100"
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


class Exchange:
    """Podepsaná spojení s Kraken Futures."""

    def __init__(self, key=None, secret=None, base=REAL):
        self.key, self.secret, self.base = key, secret, base.rstrip("/")
        self.http, self.last, self.shift = requests.Session(), 0, timedelta(0)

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
            self.shift = datetime.fromisoformat(x["serverTime"].replace("Z", "+00:00")) - datetime.now(timezone.utc)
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

    def wallet(self):
        """Hodnota účtu v USD, podíl zajištění, který není v penězích, jeho názvy a blokovaná záloha."""
        x = self.get("accounts", True)["accounts"]["flex"]
        other = {k: float(v.get("value") or 0) for k, v in x["currencies"].items() if k.upper() not in MONEY and float(v.get("value") or 0) > 0}
        return float(x["portfolioValue"]), sum(other.values()) / max(float(x["balanceValue"]), 1e-9), sorted(other), float(x.get("initialMargin") or 0)

    def positions(self):
        """{kontrakt: (počet mincí, short záporně; vstupní cena; nevypořádané financování v USD)}"""
        return {p["symbol"]: (float(p["size"]) * (1 if p["side"] == "long" else -1), float(p.get("price") or 0), float(p.get("unrealizedFunding") or 0))
                for p in self.get("openpositions", True)["openPositions"] if float(p["size"])}

    def traded(self, symbol, since):
        """Průměrná cena vlastních obchodů s kontraktem od `since`, nebo None."""
        try:
            rows = [(float(f["size"]), float(f["price"])) for f in self.get("fills", True)["fills"] if f["symbol"] == symbol and since and datetime.fromisoformat(f["fillTime"].replace("Z", "+00:00")) >= datetime.fromisoformat(since) - timedelta(seconds=2)]
        except (OSError, requests.RequestException, Refused, KeyError, TypeError, ValueError):
            return None                                                                 # nahradí ji referenční cena
        return sum(q * p for q, p in rows) / sum(q for q, _ in rows) if rows else None

    # Zápis ---------------------------------------------------------------------------------------------------------
    def send(self, order):
        """Jediné místo, odkud může odejít pokyn. Vrací (stav, provedené množství, průměrná cena)."""
        if not UNLOCKED.fullmatch(self.base):
            raise Locked("Skutečné obchodování není povolené, pokyn se neodeslal")
        limit = datetime.now(timezone.utc) + self.shift + timedelta(seconds=5)          # opožděný pokyn burza zahodí
        x = self.call("POST", "/derivatives/api/v3/sendorder", True, orderType="ioc", symbol=order["symbol"], side=order["side"], size=order["size"], limitPrice=order["limit"],
                      cliOrdId=order["id"], reduceOnly="true" if order["reduce"] else "false", processBefore=limit.isoformat(timespec="milliseconds").replace("+00:00", "Z"))
        try:
            fills = [(float(i["amount"]), float(i["price"])) for i in x["sendStatus"].get("orderEvents") or [] if i.get("type") == "EXECUTION"]
            done = sum(a for a, _ in fills)
            return x["sendStatus"]["status"], done, sum(a * p for a, p in fills) / done if done else 0.0
        except (KeyError, TypeError, ValueError, AttributeError):
            raise OSError("Nečekaná odpověď na pokyn") from None                         # mohl se provést, rozhodne nový stav burzy


# Plán ---------------------------------------------------------------------------------------------------------------
def plan(weights, base, held, market, listed, tag, collar=COLLAR):
    """Pokyny, které převedou držené pozice na cílové váhy. Nejdřív zmenšení pozic, potom zvětšení."""
    gross = sum(map(abs, weights.values()))
    if gross > GROSS:
        raise Refused(f"Cílová expozice {gross:.2f} je nad povolenou mezí {GROSS}")
    orders = []
    for s in sorted(set(weights) | set(held)):
        have, (price, active) = held.get(s, 0.0), market.get(s, (0.0, False))
        if s not in listed or not active or price <= 0:
            continue                                                                    # pozastavený kontrakt počká, zrušený vypořádá burza
        lot, tick = listed[s]["lot"], listed[s]["tick"]
        want = weights.get(s, 0.0) * base / price
        change = want - have
        closing = want == 0
        size = number(abs(have)) if closing else number(abs(change), lot)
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


class Trader:
    """Jeden průchod: ochrana před ztrátou, kontroly, plán, pokyny a porovnání se skutečným stavem burzy."""

    def __init__(self, exchange, data=DATA, bot=BOT, cap=CAP, pause=.25, patience=7.0):
        self.x, self.data, self.bot, self.cap, self.pause, self.patience = exchange, Path(data), Path(bot), cap, pause, patience
        self.data.mkdir(parents=True, exist_ok=True)
        self.file, self.s, self.listed = self.data / "stav.json", None, None

    # Stav na disku -------------------------------------------------------------------------------------------------
    def load(self):
        """mine: meze, ve kterých může být pozice bota. own, cash, funding: vlastní účetnictví nezávislé na vkladech, výběrech a kurzu eura."""
        for f in (self.file, self.file.with_suffix(".bak")):
            if f.exists():
                try:
                    self.s = json.loads(f.read_text(encoding="utf-8"))
                    return
                except ValueError:
                    continue
        if self.file.exists():
            raise Refused("Stav obchodníka nejde přečíst ani ze zálohy")
        self.s = dict(mine={}, own={}, cash=0.0, funding=0.0, accrued={}, last={}, peak=0.0, halted=False, tries=0, pending=[], bad={})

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
    def book(self, s, amount, price):
        """Změna vlastní pozice o `amount` mincí za `price`."""
        self.s["cash"] -= amount * price + abs(amount) * price * FEE
        self.s["own"][s] = round(self.s["own"].get(s, 0.0) + amount, 12)
        self.s["accrued"][s] = 0.0                                                      # financování se při změně pozice vypořádá

    def read(self):
        """Načte burzu a srovná s ní účetnictví. Nic neodmítá, aby ochrana fungovala i při potížích."""
        v = View()
        v.worth, v.share, v.other, v.margin = self.x.wallet()
        v.held, v.market = self.x.positions(), self.x.market()
        if not v.held and self.s["own"] and v.margin > 0:
            raise OSError("Kraken vrátil prázdný seznam pozic, i když drží zajištění")
        hour = int((time.time() + self.x.shift.total_seconds()) // 3600)
        if hour != self.s.get("hour"):                                                  # Kraken financování každou hodinu vypořádá a počítá znovu od nuly
            self.s["accrued"], self.s["hour"] = {}, hour
        self.s["last"] |= {s: p for s, (p, _) in v.market.items() if s in v.held or s in self.s["own"]}
        v.own, v.foreign, v.complete = {}, [], False
        for s, (size, entry, funding) in v.held.items():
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
        for s in set(self.s["own"]) | set(v.own):
            rest = v.own.get(s, 0.0) - self.s["own"].get(s, 0.0)
            if abs(rest) > 1e-12:                                                       # pokyn bez odpovědi, zásah zvenčí nebo vypořádání burzou
                self.book(s, rest, self.x.traded(s, self.s.get("seen")) or self.s["last"].get(s, 0.0))
            if s in v.own:
                now = v.held[s][2] * v.own[s] / v.held[s][0]                            # jen podíl bota, na minci může být i ruční pozice
                self.s["funding"] += now - self.s["accrued"].get(s, 0.0)
                self.s["accrued"][s] = now
        self.s["own"], self.s["mine"] = dict(v.own), {s: [q, q] for s, q in v.own.items()}
        self.s["accrued"] = {s: self.s["accrued"].get(s, 0.0) for s in v.own}
        self.s["seen"] = (datetime.now(timezone.utc) + self.x.shift).isoformat()
        v.result = self.s["cash"] + self.s["funding"] + sum(q * self.s["last"][s] for s, q in v.own.items())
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
            self.save()
            sure = True
            try:
                status, done, price = self.x.send(o)
                if done:
                    self.book(s, sign * done, price)
                    filled += 1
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
        for k in range(len(COLLARS) + 1):
            self.s["tries"] += 1
            orders = plan(weights, v.base, v.own, v.market, self.listed, f"b97-{now:%y%m%d%H%M}-{self.s['tries']}", COLLAR if weights else COLLARS[min(k, len(COLLARS) - 1)])
            orders = [o for o in orders if o["reduce"] or not only and self.s["bad"].get(o["symbol"], 0) < TRIES]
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
            v = self.read()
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
            v = self.read()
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
        v = trader.read()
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
    return v, plan(weights, v.base, v.own, v.market, x.instruments(), f"b97-{now:%y%m%d%H%M}-0"), notes + ([] if weights else [f"Vše by se zavřelo: {why}."])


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
        return
    print(f"Pokynů {len(orders)} za {sum(o['value'] for o in orders):.2f} USD:")
    for o in orders:
        print(f"{'nákup ' if o['side'] == 'buy' else 'prodej'} {o['symbol'][3:-3]:10s} {o['size']:>12s} nejhůř za {o['limit']:>12s}  {o['value']:8.2f} USD{'  zmenšuje pozici' if o['reduce'] else ''}")


if __name__ == "__main__":
    main()
