"""Živý virtuální bot 97EU2C: stejný signál jako 97EU100C, ale mince, které Kraken nemá, obchoduje na OKX Europe (X-Perps). Pokus 157.

    python eu2_bot.py --once      jeden průchod
    python eu2_bot.py --watch     trvalý provoz
    python eu2_bot.py --status    portfolio a výsledky
    python eu2_bot.py --resume    obnovení po zastavení ochranou účtu

Obchody jsou jen nanečisto na skutečných knihách obou burz. Portfolio je v reports/bot97EU2C/portfolio.html.
"""
import json
import threading
import time
import requests
import bot94 as b
import eu105 as e
import eu_bot as u
import kontrola
import portfolio

VERSION = "97EU2C"
API = "https://eea.okx.com/api/v5/"
NARROW, LOOSE = .006, .009      # nová pozice jen s polovičním rozpětím do 60 bodů, držená se smí obchodovat do 90
NEW = 3 * b.DAY                 # tak dlouho po uvedení na OKX se počká
OTHER = .1                      # při větším rozdílu ceny proti Binance jde o jinou minci
HTTP = threading.local()


def ask(path, **query):
    """Každé vlákno má vlastní spojení. Opakujeme pouze veřejné čtení."""
    for attempt in range(3):
        if not hasattr(HTTP, "session"):
            HTTP.session = requests.Session()
        try:
            r = HTTP.session.get(API + path, params=query, timeout=15, headers={"User-Agent": "paper-bot"})
            r.raise_for_status()
        except requests.RequestException as exc:
            transient = isinstance(exc, (requests.ConnectionError, requests.Timeout,
                                          requests.exceptions.ChunkedEncodingError))
            if isinstance(exc, requests.exceptions.SSLError):
                transient = False
            if exc.response is not None:
                transient = exc.response.status_code in (502, 503, 504) and "Retry-After" not in exc.response.headers
            if not transient or attempt == 2:
                raise OSError(f"OKX {path} {query.get('instId', '')} ({attempt + 1}): {exc}") from exc
            HTTP.session.close()
            del HTTP.session
            time.sleep(.5 * 2 ** attempt)
        else:
            break
    x = r.json()
    if x.get("code") != "0":
        raise OSError(f"OKX odmítla {path}: {x.get('msg')}")
    return x["data"]


class Both(u.Live):
    """Kraken má přednost, když se tam s mincí aspoň v polovině posledních třiceti dní obchodovalo dost. Jinak jde na OKX.

    Drženou minci bot nechává na burze, kde ji koupil, jinak by přesun nic nestál."""
    held, places = (), None                             # doplní bot: držené kontrakty a soubor s burzami mincí

    def __init__(self):
        super().__init__()
        self.o, self.second, self.oq = {}, None, {}

    def prepare(self, now):
        super().prepare(now)
        if self.second != self.day:
            self.o, self.second = self.listing(), self.day

    def listing(self):
        """{kontrakt Binance: (kontrakt OKX, kolik mincí má kontrakt Binance, nejmenší pokyn v jednotkách Binance)}"""
        spots, out = self.spot_bases(), {}
        try:
            before = json.loads(self.places.read_text(encoding="utf-8")) if self.places and self.places.exists() else {}
        except ValueError:
            before = {}
        live = {i["instFamily"].split("-")[0]: i for i in ask("public/instruments", instType="FUTURES")
                if i.get("ruleType") == "xperp" and i.get("instCategory") == "1" and i["state"] == "live" and i["settleCcy"] == "USD"}
        quotes = {i["instId"]: i for i in ask("market/tickers", instType="FUTURES")}
        marks = b.Binance.marks(self)
        for s in b.Binance.contracts(self):
            plain = b.spot_base(s[:-4], spots) or s[:-4]
            i = live.get(plain)
            mine = s in self.held and s in before               # držená mince zůstává na své burze, dokud tam kontrakt existuje
            busy = before[s] == "Kraken" if mine else s in self.k.at and self.k.open[-30:, self.k.at[s]].mean() >= .5
            if busy or not i:
                continue
            f = e.scale(s[:-4], plain)
            bid, ask_ = (float(quotes.get(i["instId"], {}).get(k) or 0) for k in ("bidPx", "askPx"))
            if not mine and (self.at - int(i["listTime"]) < NEW or not 0 < bid <= ask_ or not marks.get(s) or abs((bid + ask_) / 2 * f / marks[s] - 1) > OTHER):
                continue
            out[s] = i["instId"], f, float(i["ctVal"]) * float(i["ctMult"]) * float(i["lotSz"]) / f, float(i["ctVal"]) * float(i["ctMult"])
        if self.places:
            self.places.parent.mkdir(parents=True, exist_ok=True)
            self.places.write_text(json.dumps({s: "Kraken" for s in self.k.jobs} | {s: "OKX" for s in out}, sort_keys=True), encoding="utf-8")
        return out

    def marks(self):
        out = super().marks()
        self.oq = {i["instId"]: i for i in ask("market/tickers", instType="FUTURES")}
        price = {i["instId"]: i.get("markPx") for i in ask("public/mark-price", instType="FUTURES")}
        for s, (i, f, *_) in self.o.items():                # jen naše kontrakty, cizí s vadným údajem bota nezastaví
            try:
                v = float(price.get(i) or 0) * f
            except ValueError:
                continue
            if v > 0:
                out[s] = v
        return out

    def contracts(self):
        out = super().contracts()
        for s, (i, f, lot, _) in self.o.items():
            if s in out:
                out[s] = dict(out[s], step=lot, minimum=lot * self.middle(i) * f)
        return out

    def middle(self, i):
        q = self.oq.get(i, {})
        return (float(q.get("bidPx") or 0) + float(q.get("askPx") or 0)) / 2

    def half(self, s):
        if s not in self.o:
            return super().half(s)
        q = self.oq.get(self.o[s][0], {})
        bid, ask_ = float(q.get("bidPx") or 0), float(q.get("askPx") or 0)
        return min((ask_ - bid) / (ask_ + bid), .02) if 0 < bid <= ask_ else .02

    def allow(self, symbols, day, rows=90):
        out = super().allow(symbols, day, rows)
        for j, s in enumerate(symbols):
            if s in self.o:                                 # rozhoduje jen rozpětí na OKX, i kdyby Kraken minci zrovna povoloval
                out[:, j] = self.half(s) <= (LOOSE if s in self.held else NARROW)
        return out

    def book(self, s):
        if s not in self.o:
            return super().book(s)                      # i mince, kterou OKX zrušila: vypořádá se cenou Binance se srážkou 2 %
        i, f, _, size = self.o[s]
        x = ask("market/books", instId=i, sz=100)[0]
        side = lambda rows, down: sorted(((float(p) * f, float(q) * size / f) for p, q, *_ in rows), reverse=down)
        bids, asks = side(x["bids"], True), side(x["asks"], False)
        if not bids or not asks or asks[0][0] > bids[0][0] * (1 + u.WIDE):
            raise OSError("kniha OKX je prázdná nebo má moc široké rozpětí")
        return bids, asks

    def paid(self, s, start, end):
        if s not in self.o:
            return super().paid(s, start, end)
        i, f, *_ = self.o[s]
        if i not in self.oq:                                # kontrakt během dne zmizel: další platby nejsou, pozici vypořádá příští obměna
            return []
        mark = self.middle(i) * f
        return sorted((int(r["fundingTime"]), float(r.get("realizedRate") or r["fundingRate"]), mark)
                      for r in ask("public/funding-rate-history", instId=i, limit=100) if start <= int(r["fundingTime"]) <= end)


class Bot(b.Bot):
    def __init__(self, *a):
        super().__init__(*a)
        self.store = self.data / "coinbase.json"
        self.api.places = self.data / "burzy.json"
        self.api.held = set(self.s["units"]) if self.s else set()      # dřív než se bot poprvé zeptá na čas a sestaví seznam burz

    def step(self):
        self.api.held = set(self.s["units"]) if self.s else set()
        return super().step()

    def write(self):
        super().write()
        portfolio.write(self, "Krakenu a OKX", check=kontrola.check(self))


if __name__ == "__main__":
    b.DATA, b.REPORT = b.ROOT / "data" / f"bot{VERSION}", b.ROOT / "reports" / f"bot{VERSION}"
    b.SETTLE = 1_080_000                                # osmnáct minut po celé, aby se tři boti nepřetahovali o limit požadavků Binance
    b.main(Both, VERSION, Bot, __doc__)
