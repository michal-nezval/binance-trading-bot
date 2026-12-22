"""Živý virtuální bot 97EU100: signál z veřejných dat Binance, obchody nanečisto na skutečných knihách Krakenu. Bez klíčů a bez pokynů.

    python eu_bot.py --once      jeden průchod
    python eu_bot.py --watch     trvalý provoz
    python eu_bot.py --status    portfolio a výsledky
    python eu_bot.py --resume    obnovení po zastavení ochranou účtu

Portfolio pro prohlížeč je v reports/bot97EU100/portfolio.html, samo se obnovuje.
"""
import json
from html import escape
from types import SimpleNamespace
import pandas as pd
import bot94 as b
import eu105 as e

VERSION = "97EU100"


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

    def book(self, s):
        if s not in self.k.jobs:                        # Kraken minci zrušil, vypořádá se cenou z Binance se srážkou 2 %
            price = super().marks()[s]
            return [(price * .98, 1e18)], [(price * 1.02, 1e18)]
        symbol, f = self.k.jobs[s]
        x = (e.ask(e.API + "orderbook", symbol=symbol) or {}).get("orderBook")
        if not x or self.quotes.get(symbol, {}).get("suspended"):
            raise OSError("s mincí se teď neobchoduje")         # ostatní se provedou, tahle počká na další průchod
        side = lambda rows, down: sorted(((float(p) * f, float(q) / f) for p, q in rows), reverse=down)
        return side(x["bids"], True), side(x["asks"], False)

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


STYLE = """body{font:16px/1.45 system-ui,sans-serif;max-width:60rem;margin:auto;padding:1rem;background:#fff;color:#191919}
h1{font-size:1.3rem;margin:0}h2{font-size:1.05rem;margin:1.6rem 0 .4rem}.v{font-size:2.4rem;font-weight:650;margin:.2rem 0}.m{color:#666}.u{color:#006c10}.d{color:#b3261e}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(17rem,1fr));gap:0 2rem}table{border-collapse:collapse;width:100%}td,th{padding:.2rem .3rem;border-bottom:1px solid #e7e7e7;text-align:right;font-variant-numeric:tabular-nums}
td:first-child,th:first-child{text-align:left}th{font-weight:500;color:#666}svg{width:100%;height:auto}path{fill:none;stroke:#257de0;stroke-width:2.5;stroke-linejoin:round}line{stroke:#c2c2c2}.r{display:flex;justify-content:space-between;font-size:.8rem;margin-bottom:.6rem}
@media(prefers-color-scheme:dark){body{background:#191919;color:#efefef}.m,th{color:#9c9c9c}.u{color:#53c556}.d{color:#ff8a80}td,th{border-color:#303030}path{stroke:#338ced}line{stroke:#474747}}"""


def num(v, k=2, sign=False):
    return (f"{v:+,.{k}f}" if sign else f"{v:,.{k}f}").replace(",", "\u00a0").replace(".", ",").replace("-", "−")


def color(v):
    return "u" if v > 0 else "d" if v < 0 else ""


def clock(v):
    return pd.Timestamp(int(v), unit="ms", tz="UTC").tz_convert("Europe/Prague").strftime("%d. %m. %H:%M")


def curve(at, value, start, width=900, height=220):
    """Hodnota účtu v čase, vodorovná čára je počáteční částka."""
    if len(value) < 2:
        return ""
    step = -(-len(value) // 1500)                       # delší historie se prořídí, poslední bod zůstane
    at, value = at[::-1][::step][::-1], value[::-1][::step][::-1]
    low, high = min(value.min(), start), max(value.max(), start)
    pad = (high - low) * .08 or .01
    low, high = low - pad, high + pad
    x = 8 + (at - at[0]) / (at[-1] - at[0]) * (width - 16)
    y = height - 8 - (value - low) / (high - low) * (height - 16)
    line = height - 8 - (start - low) / (high - low) * (height - 16)
    return (f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Vývoj hodnoty účtu"><line x1="8" x2="{width - 8}" y1="{line:.1f}" y2="{line:.1f}"/><path d="M' + "L".join(f"{a:.1f},{b:.1f}" for a, b in zip(x, y)) + f'"/></svg><div class="m r"><span>{clock(at[0])}</span><span>čára = začátek {num(start, 0)} USD</span><span>{clock(at[-1])}</span></div>')


def page(s, equity, trades, stop, note=""):
    """Portfolio jako stránka do prohlížeče. Den se počítá podle českého času."""
    now, start = s["equity"], s["capital"]
    date = pd.to_datetime(equity.time, unit="ms", utc=True).dt.tz_convert("Europe/Prague").dt.date
    today = equity[date == date.iloc[-1]]
    before = equity[equity.time < today.time.iloc[0]].equity
    day = now - (before.iloc[-1] if len(before) else start)
    rows = sorted(((a.removesuffix("USDT"), q * s["marks"][a], (s["marks"][a] - s["entry"][a]) * q) for a, q in s["units"].items()), key=lambda r: -abs(r[1]))
    table = lambda rows: "<table><tr><th>Mince<th>USD<th>Zisk</tr>" + "".join(f'<tr><td>{escape(a)}<td>{num(abs(v))}<td class="{color(g)}">{num(g, sign=True)}</tr>' for a, v, g in rows) + "</table>"
    long, short = [r for r in rows if r[1] > 0], [r for r in rows if r[1] < 0]
    last = "".join(f"<tr><td>{clock(t.time)}<td>{escape(t.side)}<td>{escape(t.symbol.removesuffix('USDT'))}<td>{num(t.value)}</tr>" for t in trades.iloc[::-1].head(40).itertuples())
    fall = 1 - now / s["peak"]
    halted = "<p class=d><b>Bot je zastavený ochranou účtu.</b></p>" if s["halted"] else ""
    halted += f"<p class=d>{escape(note)}</p>" if note else ""
    # Stránka sama pozná, že ji bot přestal přepisovat.
    halted += f"<p class=d id=old hidden><b>Pozor, bot se od posledního stavu neozval.</b> Podrobnosti jsou v souboru chyba.txt.</p><script>if(Date.now()-{int(s['seen'])}>1200000)document.getElementById('old').hidden=false</script>"
    return (f'<!doctype html><html lang="cs"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="refresh" content="60"><title>{num(now)} USD · bot {VERSION}</title><style>{STYLE}</style>'
            f'<h1>Virtuální bot {VERSION}</h1><div class="m">Stav {clock(s["seen"])}. Obchody nanečisto na skutečných cenách Krakenu.</div>{halted}<div class="v">{num(now)} USD</div>'
            f'<div>Dnes <b class="{color(day)}">{num(day, sign=True)}</b> · od začátku <b class="{color(now - start)}">{num(now - start, sign=True)} USD ({num((now / start - 1) * 100, sign=True)} %)</b> · pokles z maxima {num(fall * 100)} % (při {stop * 100:.0f} % vše zavře)</div>'
            f'{curve(equity.time.to_numpy(float), equity.equity.to_numpy(float), start)}'
            f'<div class="m">Obchodů {s["trades"]} · poplatky {num(s["fees"])} · skluz {num(s["slippage"])} · financování {num(s["funding"], sign=True)} USD</div>'
            f'<div class="two"><div><h2>Koupeno: {len(long)} mincí za {num(sum(r[1] for r in long))} USD</h2>{table(long)}</div><div><h2>Prodáno nakrátko: {len(short)} mincí za {num(-sum(r[1] for r in short))} USD</h2>{table(short)}</div></div>'
            f'<h2>Poslední obchody</h2><table><tr><th>Čas<th>Pokyn<th>Mince<th>USD</tr>{last}</table></html>')


class Bot(b.Bot):
    def write(self):
        super().write()
        read = lambda name: pd.read_csv(self.data / name, on_bad_lines="skip").dropna()      # nedopsaný řádek po výpadku proudu
        trades = read("trades.csv") if (self.data / "trades.csv").exists() else pd.DataFrame(columns=["time", "side", "symbol", "value"])
        old = pd.Timestamp(self.s["seen"], unit="ms") >= pd.Timestamp(self.meta["quarter"]) + pd.DateOffset(months=3)
        tmp = self.report / "portfolio.tmp"
        tmp.write_text(page(self.s, read("equity.csv"), trades, self.stop, "Model je starší než čtvrtletí, stáhněte nový příkazem git pull origin main." if old else ""), encoding="utf-8")
        tmp.replace(self.report / "portfolio.html")
        names = self.data / "kontrakty.tmp"             # převod názvů pro obchod.py
        names.write_text(json.dumps({s: k for s, (k, _) in self.api.k.jobs.items()}), encoding="utf-8")
        names.replace(self.data / "kontrakty.json")


if __name__ == "__main__":
    b.DATA, b.REPORT = b.ROOT / "data" / f"bot{VERSION}", b.ROOT / "reports" / f"bot{VERSION}"
    b.SETTLE = 780_000                                  # třináct minut po celé, aby se s botem 94 nepřetahoval o limit požadavků Binance
    b.main(Live, VERSION, Bot, __doc__)
