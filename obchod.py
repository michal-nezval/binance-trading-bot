"""Pokyny pro Kraken Futures podle rozhodnutí bota 97EU100. Zatím jen nanečisto: na skutečnou burzu tento program nic poslat neumí.

    python obchod.py --nanecisto     vypíše pokyny, které by poslal (bez klíče s prázdným účtem, s klíčem podle skutečného)
    python obchod.py --klic          uloží klíč do úložiště systému Windows
    python obchod.py --kontrola      ověří klíč a účet, jen čte

Klíč stačí jen pro čtení. Do souborů, výpisů ani chyb se nikdy nezapisuje.
"""
import argparse, base64, csv, hashlib, hmac, json, time
from datetime import datetime, timedelta, timezone
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from pathlib import Path
from urllib.parse import urlencode, urlsplit
import requests

ROOT = Path(__file__).resolve().parent
BOT, DATA = ROOT / "data" / "bot97EU100", ROOT / "data" / "obchod97EU100"
REAL = "https://futures.kraken.com"
UNLOCKED = ("127.0.0.1",)       # kam se smí posílat pokyny: jen napodobenina burzy v testech
CAP = 100.0                     # nejvýš s kolika USD se obchoduje, i kdyby na účtu bylo víc
GROSS, SINGLE = 1.55, .16       # nejvyšší hrubá expozice a nejvyšší jednotlivý pokyn jako násobek obchodované částky
STOP = .20                      # ztráta z obchodované částky, při které se vše zavře
BAND, COLLAR = .001, .01        # nejmenší změna a nejhorší přijatelná cena proti referenční ceně burzy
MONEY = {"USD", "EUR", "GBP", "CHF", "USDC", "EURC", "USDG"}
SERVICE = "binance-trading-bot kraken futures"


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
        if method == "GET":
            r = self.http.get(self.base + path + ("?" + data if data else ""), headers=headers, timeout=15)
        else:
            r = self.http.request(method, self.base + path, data=data, headers=headers | {"Content-Type": "application/x-www-form-urlencoded"}, timeout=15)
        try:
            x = r.json()
        except ValueError:
            raise OSError(f"Kraken odpověděl {r.status_code} bez dat: {path}") from None
        if x.get("serverTime"):
            self.shift = datetime.fromisoformat(x["serverTime"].replace("Z", "+00:00")) - datetime.now(timezone.utc)
        if r.status_code >= 400 or x.get("result") == "error":
            raise Refused(f"Kraken odmítl {path}: {x.get('error') or x.get('message') or r.status_code}")
        return x

    def get(self, name, private=False, **query):
        return self.call("GET", "/derivatives/api/v3/" + name, private, **query)

    # Čtení ---------------------------------------------------------------------------------------------------------
    def instruments(self):
        return {i["symbol"]: dict(lot=10.0 ** -i["contractValueTradePrecision"], tick=float(i["tickSize"])) for i in self.get("instruments")["instruments"]
                if i.get("tradeable") and i["symbol"].startswith("PF_")}

    def marks(self):
        return {i["symbol"]: float(i["markPrice"]) for i in self.get("tickers")["tickers"] if i.get("markPrice") and not i.get("suspended")}

    def permissions(self):
        return self.call("GET", "/api/auth/v1/api-keys/v3/check", True)["permissions"]

    def wallet(self):
        """Hodnota účtu v USD a podíl zajištění, který není v penězích."""
        x = self.get("accounts", True)["accounts"]["flex"]
        other = {k: float(v.get("value") or 0) for k, v in x["currencies"].items() if k.upper() not in MONEY and float(v.get("value") or 0) > 0}
        return float(x["portfolioValue"]), sum(other.values()) / max(float(x["balanceValue"]), 1e-9), sorted(other)

    def positions(self):
        """{kontrakt: počet mincí, short záporně}"""
        return {p["symbol"]: float(p["size"]) * (1 if p["side"] == "long" else -1) for p in self.get("openpositions", True)["openPositions"] if float(p["size"])}

    # Zápis ---------------------------------------------------------------------------------------------------------
    def send(self, order):
        """Jediné místo, odkud může odejít pokyn. Vrací (stav, provedené množství, průměrná cena)."""
        if urlsplit(self.base).hostname not in UNLOCKED:
            raise Locked("Skutečné obchodování není povolené, pokyn se neodeslal")
        limit = datetime.now(timezone.utc) + self.shift + timedelta(seconds=5)          # opožděný pokyn burza zahodí
        x = self.call("POST", "/derivatives/api/v3/sendorder", True, orderType="ioc", symbol=order["symbol"], side=order["side"], size=order["size"], limitPrice=order["limit"],
                      cliOrdId=order["id"], reduceOnly="true" if order["reduce"] else "false", processBefore=limit.isoformat(timespec="milliseconds").replace("+00:00", "Z"))["sendStatus"]
        fills = [(float(i["amount"]), float(i["price"])) for i in x.get("orderEvents") or [] if i.get("type") == "EXECUTION"]
        done = sum(a for a, _ in fills)
        return x["status"], done, sum(a * p for a, p in fills) / done if done else 0.0


# Rozhodnutí a plán ---------------------------------------------------------------------------------------------------
def decision(folder, now):
    """Dnešní váhy bota. Starší rozhodnutí se nepoužije."""
    day = f"{now:%Y-%m-%d}"
    file = Path(folder) / "decisions" / f"{day}.json"
    if not file.exists():
        raise Refused(f"Bot pro {day} ještě nerozhodl")
    x = json.loads(file.read_text(encoding="utf-8"))
    if x["day"][:10] != day:
        raise Refused("Datum rozhodnutí nesouhlasí")
    return x["weights"]


def translate(weights, listed, aliases, spots):
    """Názvy kontraktů Binance na kontrakty Krakenu. Váha je podíl účtu, násobek mincí v kontraktu tedy nevadí."""
    from bot94 import spot_base
    out, left = {}, []
    for s, w in weights.items():
        plain = spot_base(s[:-4], spots) or s[:-4]
        symbol = next((f"PF_{a}USD" for a in aliases.get(plain, (plain,)) if f"PF_{a}USD" in listed), None)
        if symbol is None:
            left.append(s)
        elif symbol in out:
            raise Refused(f"Dva kontrakty míří na {symbol}")
        else:
            out[symbol] = float(w)
    return out, left


def plan(weights, base, held, marks, listed, tag):
    """Pokyny, které převedou držené pozice na cílové váhy. Nejdřív zmenšení pozic, potom zvětšení."""
    gross = sum(map(abs, weights.values()))
    if gross > GROSS:
        raise Refused(f"Cílová expozice {gross:.2f} je nad povolenou mezí {GROSS}")
    orders = []
    for s in sorted(set(weights) | set(held)):
        have, price = held.get(s, 0.0), marks.get(s)
        if s not in listed or not price:
            continue                                                                    # zrušený nebo pozastavený kontrakt vypořádá burza
        lot, tick = listed[s]["lot"], listed[s]["tick"]
        want = weights.get(s, 0.0) * base / price
        change = want - have
        closing = want == 0
        size = number(abs(have)) if closing else number(abs(change), lot)
        if size <= 0 or not closing and float(size) * price < BAND * base:
            continue
        side, buy = ("buy", True) if change > 0 else ("sell", False)
        part = [(size, abs(have) > 0 and have * change < 0 and float(size) <= abs(have) + 1e-12)]
        if have * change < 0 and float(size) > abs(have) + 1e-12:                       # obrat pozice: nejdřív zavřít, potom otevřít
            part = [(number(abs(have)), True), (number(float(size) - abs(have), lot), False)]
        for i, (q, reduce) in enumerate(part):
            if q <= 0:
                continue
            if not reduce and float(q) * price > SINGLE * base:
                raise Refused(f"Pokyn {s} za {float(q) * price:.2f} USD je nad mezí jednoho pokynu")
            limit = number(price * (1 + COLLAR if buy else 1 - COLLAR), tick, up=not buy)
            orders.append(dict(id=f"{tag}-{s[3:-3]}-{i}", symbol=s, side=side, size=text(q), limit=text(limit), reduce=reduce, value=round(float(q) * price, 4)))
    return sorted(orders, key=lambda o: (not o["reduce"], o["symbol"]))


class Trader:
    """Jeden průchod: kontroly, plán, odeslání a porovnání se skutečným stavem burzy."""

    def __init__(self, exchange, data=DATA, bot=BOT, cap=CAP, pause=.25, patience=7.0):
        self.x, self.data, self.bot, self.cap, self.pause, self.patience = exchange, Path(data), Path(bot), cap, pause, patience
        self.data.mkdir(parents=True, exist_ok=True)
        f = self.data / "stav.json"
        self.s = json.loads(f.read_text(encoding="utf-8")) if f.exists() else dict(mine=[], peak=None, halted=False, day=None, tries=0)

    def save(self):
        tmp = self.data / "stav.tmp"
        tmp.write_text(json.dumps(self.s, indent=1), encoding="utf-8")
        tmp.replace(self.data / "stav.json")

    def log(self, row):
        f = self.data / "pokyny.csv"
        new = not f.exists()
        with f.open("a", newline="", encoding="utf-8") as h:
            w = csv.DictWriter(h, list(row))
            if new:
                w.writeheader()
            w.writerow(row)

    def check(self):
        """Podmínky, bez kterých se neobchoduje. Vrací (částka k obchodování, držené pozice, hodnota účtu)."""
        p = self.x.permissions()
        if p.get("transfer") != "NO_ACCESS":
            raise Refused("Klíč smí převádět peníze. Vytvořte nový, který to nemá povolené")
        worth, share, other = self.x.wallet()
        if share > .02:
            raise Refused("Na účtu futures jsou kryptoměny jako zajištění (" + ", ".join(other) + "). Jejich kurz by rušil ochranu účtu")
        held = self.x.positions()
        foreign = sorted(set(held) - set(self.s["mine"]))
        if foreign:
            raise Refused("Na účtu jsou pozice, které neotevřel bot: " + ", ".join(foreign))
        return min(worth, self.cap), held, worth

    def limit_loss(self, worth):
        """Ztráta se měří proti nejvyšší hodnotě účtu, ale v poměru k obchodované částce."""
        self.s["peak"] = max(self.s["peak"] or worth, worth)
        if worth < self.s["peak"] - STOP * min(self.s["peak"], self.cap):
            self.s["halted"] = True
        self.save()
        return self.s["halted"]

    def execute(self, orders):
        """Pošle pokyny po jednom. Nejistý výsledek se nikdy neopakuje naslepo, rozhodne až nový stav burzy."""
        unsure = False
        for o in orders:
            if not o["reduce"] and unsure:
                break
            self.s["mine"] = sorted(set(self.s["mine"]) | {o["symbol"]})                # zapsat dřív, než pokyn odejde
            self.save()
            try:
                status, done, price = self.x.send(o)
            except (OSError, requests.RequestException) as e:
                status, done, price, unsure = "nejisté: " + type(e).__name__, 0.0, 0.0, True
            except Refused as e:
                status, done, price = str(e)[:120], 0.0, 0.0
            self.log(dict(time=f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}", **{k: o[k] for k in ("id", "symbol", "side", "size", "limit", "reduce", "value")}, status=status, filled=done, price=price))
            time.sleep(self.pause)
        if unsure:
            time.sleep(self.patience)                                                   # déle, než platí processBefore
        return unsure

    def step(self, weights, listed, marks, now, rounds=3):
        """Dovede účet k cílovým vahám. Každé kolo vychází ze skutečných pozic na burze."""
        base, held, worth = self.check()
        if self.limit_loss(worth):
            weights = {}
        day = f"{now:%Y%m%d}"
        if self.s["day"] != day:
            self.s["day"], self.s["tries"] = day, 0
        for _ in range(rounds):
            self.s["tries"] += 1
            self.save()
            orders = plan(weights, base, held, marks, listed, f"b97-{day}-{self.s['tries']}")
            if not orders:
                break
            self.execute(orders)
            held = self.x.positions()
            self.s["mine"] = sorted(set(held))
            self.save()
        return held

    def close_all(self, listed, marks, now):
        """Zavře všechny pozice bota a zastaví ho."""
        self.s["halted"] = True
        self.save()
        return self.step({}, listed, marks, now)


# Příkazy --------------------------------------------------------------------------------------------------------------
def stored():
    try:
        import keyring
    except ImportError:
        return None, None
    return keyring.get_password(SERVICE, "key"), keyring.get_password(SERVICE, "secret")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = a.add_mutually_exclusive_group(required=True)
    for k in ("nanecisto", "klic", "kontrola"):
        g.add_argument("--" + k, action="store_true")
    a = a.parse_args()
    if a.klic:
        import getpass, keyring
        key, secret = getpass.getpass("Veřejná část klíče (nevypisuje se): ").strip(), getpass.getpass("Soukromá část klíče (nevypisuje se): ").strip()
        base64.b64decode(secret, validate=True)
        p = Exchange(key, secret).permissions()
        if p.get("transfer") != "NO_ACCESS":
            raise SystemExit("Klíč smí převádět peníze, proto se neuložil. Vytvořte jiný, který to nemá povolené.")
        keyring.set_password(SERVICE, "key", key)
        keyring.set_password(SERVICE, "secret", secret)
        print("Klíč je uložený v úložišti systému. Oprávnění k obchodování:", p.get("general"))
        return
    x = Exchange(*stored())
    trader = Trader(x)
    if a.kontrola:
        base, held, worth = trader.check()
        print(f"Účet {worth:.2f} USD, obchodovalo by se s {base:.2f} USD, pozic {len(held)}. Nic se neposlalo.")
        return
    from bot94 import Binance
    from kraken102 import RENAMED
    now = datetime.now(timezone.utc)
    listed, marks = x.instruments(), x.marks()
    weights, left = translate(decision(BOT, now), listed, RENAMED, Binance().spot_bases())
    base, held, worth = trader.check() if x.key else (CAP, {}, CAP)
    orders = plan(weights, base, held, marks, listed, f"b97-{now:%Y%m%d}-0")
    print(f"NANEČISTO, nic se neposílá. Účet {worth:.2f} USD, obchodovaná částka {base:.2f} USD, pokynů {len(orders)} za {sum(o['value'] for o in orders):.2f} USD.")
    for o in orders:
        print(f"{'nákup ' if o['side'] == 'buy' else 'prodej'} {o['symbol'][3:-3]:10s} {o['size']:>12s} nejhůř za {o['limit']:>12s}  {o['value']:8.2f} USD{'  zmenšuje pozici' if o['reduce'] else ''}")
    if left:
        print("Kraken nenabízí:", ", ".join(left))


if __name__ == "__main__":
    main()
