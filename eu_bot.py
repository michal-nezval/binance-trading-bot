"""Živý virtuální bot 97EU100C: signál z veřejných dat Binance a Coinbase, obchody nanečisto na skutečných knihách Krakenu. Bez klíčů a bez pokynů.

    python eu_bot.py --once      jeden průchod
    python eu_bot.py --watch     trvalý provoz
    python eu_bot.py --status    portfolio a výsledky
    python eu_bot.py --resume    obnovení po zastavení ochranou účtu

Portfolio pro prohlížeč je v reports/bot97EU100C/portfolio.html, samo se obnovuje.
"""
import json
from types import SimpleNamespace
import pandas as pd
import bot94 as b
import eu105 as e
import kontrola
import portfolio

VERSION = "97EU100C"            # do 22. prosince 2026 běžel 97EU100 bez signálu z Coinbase, ten pokračuje v cloudu


WARNING = "<b>Pozor, bot se od posledního stavu neozval.</b> Podrobnosti jsou v souboru chyba.txt."
MOVED = f'<b>Tento účet skončil 22. prosince 2026.</b> Nový běží na stránce <a href="../bot{VERSION}/portfolio.html">bot {VERSION}</a>.'
WIDE = .02                      # při širším rozpětí se neobchoduje, pokyn se zkouší znovu každých pět minut


class Live(b.Binance):
    """Binance dodává signál, Kraken ceny, nabídku mincí, nejmenší pokyny a financování."""

    def __init__(self):
        super().__init__()
        self.k, self.day, self.at, self.quotes, self.rates = None, None, 0, {}, {}

    def prepare(self, now):
        """Jednou denně: co se dá na Krakenu obchodovat podle posledních 122 dní."""
        day = now // e.DAY * e.DAY
        if self.day != day:
            names = sorted(set(super().contracts()) | set(self.k.jobs if self.k else ()))     # minci zrušenou jen na Binance dál oceňuje Kraken
            self.k = e.Kraken(SimpleNamespace(first=pd.Timestamp(day, unit="ms"), end=pd.Timestamp(day, unit="ms"), spot=self.spot_bases(), rates=names, clock=day))
            self.day = day

    def now(self):
        self.at = super().now()
        self.prepare(self.at)
        return self.at

    def tickers(self):
        out = {i["symbol"]: i for i in e.ask(e.API + "tickers")["tickers"]}
        if len(out) < 40:
            raise ValueError("Kraken nevrátil dost kotací")
        hour = self.at // e.HOUR * e.HOUR
        self.rates[hour] = {s: i["relativeFundingRate"] for s, i in out.items() if i.get("relativeFundingRate") is not None}
        self.rates = {h: r for h, r in self.rates.items() if h > hour - 48 * e.HOUR}
        return out

    def marks(self):
        self.quotes = self.tickers()
        return {s: float(self.quotes[k]["markPrice"]) * f for s, (k, f) in self.k.jobs.items() if self.quotes.get(k, {}).get("markPrice")}

    def contracts(self):
        out = super().contracts()
        for s, (k, f) in self.k.jobs.items():
            price = float(self.quotes.get(k, {}).get("markPrice") or 0) * f
            if s in out:
                out[s] = dict(out[s], step=self.k.lot[s], minimum=self.k.lot[s] * price)
        return out

    def allow(self, symbols, day, rows=90):
        return self.k.allow(symbols, day, rows)

    def half(self, s):
        """Poloviční rozpětí mince podle poslední kotace."""
        q = self.quotes.get(self.k.jobs.get(s, ("",))[0], {})
        bid, ask = float(q.get("bid") or 0), float(q.get("ask") or 0)
        return min((ask - bid) / (ask + bid), .02) if 0 < bid <= ask else .02

    def book(self, s):
        if s not in self.k.jobs:                        # Kraken minci zrušil, vypořádá se cenou z Binance se srážkou 2 %
            price = super().marks()[s]
            return [(price * .98, 1e18)], [(price * 1.02, 1e18)]
        symbol, f = self.k.jobs[s]
        x = (e.ask(e.API + "orderbook", symbol=symbol) or {}).get("orderBook")
        q = self.quotes.get(symbol, {})
        if not x or q.get("suspended") or q.get("postOnly"):
            raise OSError("s mincí se teď neobchoduje")         # ostatní se provedou, tahle počká na další průchod
        side = lambda rows, down: sorted(((float(p) * f, float(q) / f) for p, q in rows), reverse=down)
        bids, asks = side(x["bids"], True), side(x["asks"], False)
        if not bids or not asks or asks[0][0] > bids[0][0] * (1 + WIDE):
            raise OSError("kniha je prázdná nebo má moc široké rozpětí")     # XPL v prosinci 2025: prodejní strana o 90 % výš
        return bids, asks

    def paid(self, s, start, end):
        """Hodinové sazby Krakenu. Zaznamenané z kotací, po výpadku z historie."""
        if s not in self.k.jobs:
            return []
        symbol, f = self.k.jobs[s]
        hours = range(-(-start // e.HOUR) * e.HOUR, end + 1, e.HOUR)
        known = {h: self.rates[h][symbol] for h in hours if symbol in self.rates.get(h, {})}
        if len(known) < len(hours):
            rows = (e.ask(e.API + "historical-funding-rates", symbol=symbol) or {}).get("rates", [])
            known = {int(pd.Timestamp(i["timestamp"]).timestamp() * 1000): i["relativeFundingRate"] for i in rows[-24 * 60:]} | known
        mark = float(self.quotes.get(symbol, {}).get("markPrice") or 0) * f
        return [(h, float(known[h]), mark) for h in hours if known.get(h) is not None]


class Bot(b.Bot):
    def __init__(self, *a):
        super().__init__(*a)
        self.store = self.data / "coinbase.json"
        old = self.report.parent / "bot97EU100" / "portfolio.html"      # stará stránka se už nemění, místo varování odkáže na novou
        try:
            text = old.read_text(encoding="utf-8")
            if WARNING in text:
                old.write_text(text.replace(WARNING, MOVED), encoding="utf-8")
        except (OSError, ValueError):
            pass

    def write(self):
        super().write()
        portfolio.write(self, "Krakenu", check=kontrola.check(self))
        names = self.data / "kontrakty.tmp"             # převod názvů pro obchod.py
        names.write_text(json.dumps({s: k for s, (k, _) in self.api.k.jobs.items()}), encoding="utf-8")
        names.replace(self.data / "kontrakty.json")


if __name__ == "__main__":
    b.DATA, b.REPORT = b.ROOT / "data" / f"bot{VERSION}", b.ROOT / "reports" / f"bot{VERSION}"
    b.SETTLE = 780_000                                  # třináct minut po celé, aby se s botem 94 nepřetahoval o limit požadavků Binance
    b.main(Live, VERSION, Bot, __doc__)
