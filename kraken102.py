"""Pokus 102: přenos verze 94 na perpetualy Krakenu. Pravidla v PLAN102.md. Jen veřejná data bez klíče.

    python kraken102.py ceny       hodinové svíčky a sazby (i zrušené kontrakty)
    python kraken102.py knihy      opakované měření rozpětí a hloubky, běží do zastavení
    python kraken102.py vysledek
"""
import concurrent.futures as cf, json, sys, threading, time
from pathlib import Path
import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent / "data" / "kraken"
API, CHART = "https://futures.kraken.com/derivatives/api/v3/", "https://futures.kraken.com/api/charts/v1/trade/"
START, HOUR = pd.Timestamp("2022-03-22"), 3600
RENAMED = {"BTC": ("XBT",), "DOGE": ("DOGE", "XDG"), "RENDER": ("RENDER", "RNDR"), "POL": ("POL", "MATIC"), "MATIC": ("MATIC",), "S": ("S",)}
LOCAL, GATE = threading.local(), threading.Semaphore(6)


def ask(url, **query):
    if not hasattr(LOCAL, "s"):
        LOCAL.s = requests.Session()
    for k in range(6):
        try:
            with GATE:
                r = LOCAL.s.get(url, params=query, timeout=30)
        except requests.RequestException:
            if k == 5:
                raise
            time.sleep(2 ** k)
            continue
        if r.status_code in (400, 404):
            return None
        if r.ok:
            return r.json()
        time.sleep(2 ** k)
    r.raise_for_status()


def candles(symbol, stop):
    out, at = [], int(START.timestamp())
    while at < stop:
        x = ask(f"{CHART}{symbol}/1h", **{"from": at, "to": stop})
        c = (x or {}).get("candles") or []
        out += [(i["time"] // 1000, *(float(i[k]) for k in ("open", "high", "low", "close", "volume"))) for i in c]
        if not c or not x.get("more_candles"):
            break
        at = c[-1]["time"] // 1000 + HOUR
    return out


def funding(symbol):
    x = ask(API + "historical-funding-rates", symbol=symbol)
    return [(int(pd.Timestamp(i["timestamp"]).timestamp()), i["relativeFundingRate"]) for i in (x or {}).get("rates", [])]


def prices():
    ROOT.mkdir(parents=True, exist_ok=True)
    w = np.load(ROOT.parent / "trend91" / "weights94.npz", allow_pickle=True)
    names, stop = list(w["names"]), int(time.time())
    n = (stop - int(START.timestamp())) // HOUR

    def one(name):
        for alias in RENAMED.get(name, (name,)):
            symbol = f"PF_{alias}USD"
            c = candles(symbol, stop)
            if c:
                return name, symbol, c, funding(symbol)
        return name, None, [], []
    bars, rate, found = np.full((n, len(names), 5), np.nan, np.float32), np.full((n, len(names)), np.nan, np.float32), {}
    with cf.ThreadPoolExecutor(6) as ex:
        for j, (name, symbol, c, f) in enumerate(ex.map(one, names)):
            if symbol:
                found[name] = symbol
                c = np.array(c)
                i = ((c[:, 0] - START.timestamp()) // HOUR).astype(int)
                k = (i >= 0) & (i < n) & (c[:, 5] > 0)              # hodina bez obchodu jen opakuje poslední cenu
                bars[i[k], j] = c[k, 1:]
                for at, r in f:
                    h = int((at - START.timestamp()) // HOUR)
                    if 0 <= h < n:
                        rate[h, j] = r
            if j % 40 == 0:
                print(j, len(names), len(found), flush=True)
    np.save(ROOT / "bars.npy", bars)
    np.save(ROOT / "rate.npy", rate)
    (ROOT / "names.json").write_text(json.dumps(dict(names=names, symbols=found, start=str(START))))
    print("kontraktů", len(found), bars.shape, "hodin s obchodem", round(float(np.isfinite(bars[:, [names.index(a) for a in found], 0]).mean()), 3))


def sweep(levels, usd):
    left, qty = usd, 0.0
    for price, size in levels:
        take = min(left, price * size)
        qty += take / price
        left -= take
        if left <= 1e-9:
            return usd / qty
    return np.nan


def books(sizes=(100, 500)):
    symbols = sorted(json.loads((ROOT / "names.json").read_text())["symbols"].items())
    listed = {i["symbol"] for i in ask(API + "instruments")["instruments"]}
    symbols = [(a, s) for a, s in symbols if s in listed]
    while True:
        t0, rows = time.time(), []
        for name, symbol in symbols:
            x = ask(API + "orderbook", symbol=symbol)
            if x:
                b = sorted(x["orderBook"]["bids"], reverse=True)
                a = sorted(x["orderBook"]["asks"])
                if a and b:
                    mid = (a[0][0] + b[0][0]) / 2
                    rows.append(dict(at=int(time.time()), name=name, spread=(a[0][0] / b[0][0] - 1) * 1e4,
                                     **{f"cost{u}": ((sweep(a, u) - sweep(b, u)) / 2 / mid) * 1e4 for u in sizes}))
            time.sleep(.2)
        pd.DataFrame(rows).to_csv(ROOT / "books.csv", mode="a", header=not (ROOT / "books.csv").exists(), index=False)
        print(time.strftime("%H:%M"), len(rows), flush=True)
        time.sleep(max(0, 900 - (time.time() - t0)))


def cost(turnover, table=None):
    """Poloviční rozpětí a průchod knihou pro 100 USD v bazických bodech podle denního obratu. Přímka v logaritmech přes dnešní mince."""
    b = pd.read_csv(ROOT / "books.csv").groupby("name")[["spread", "cost100", "cost500"]].median() if table is None else table
    x = np.log(turnover.reindex(b.index).clip(lower=1e3))
    k = np.isfinite(x) & np.isfinite(b.cost100) & (b.cost100 > 0)
    slope, base = np.polyfit(x[k], np.log(b.cost100[k]), 1)
    return b, lambda q: np.exp(base + slope * np.log(np.clip(q, 1e3, None)))


def account(w, price, pay, fee, slip):
    """Denní účet: obrat proti posunutým vahám, náklady po mincích."""
    ret = np.zeros_like(price)
    ret[:-1] = price[1:] / price[:-1] - 1
    ret = np.where(np.isfinite(ret), ret, 0)
    pnl = w * ret
    drift = np.vstack([np.zeros((1, w.shape[1])), w[:-1] * (1 + ret[:-1])]) / (1 + np.concatenate([[0], pnl[:-1].sum(1)]))[:, None]
    trade = np.abs(w - drift)
    return dict(gross=pnl.sum(1), fund=-(w * pay).sum(1), cost=(trade * (fee + slip)).sum(1), turnover=trade.sum(1))


def market():
    """Ceny, sazby, dostupnost a náklady Krakenu ve dnech a sloupcích laboratoře."""
    import cross93 as x
    import lab95 as l
    import neutral94 as v
    lab, m = l.Lab("full"), json.loads((ROOT / "names.json").read_text())
    bars, rate = np.load(ROOT / "bars.npy", mmap_mode="r"), np.load(ROOT / "rate.npy")
    p, at = lab.p, START + pd.to_timedelta(np.arange(len(bars)), "h")
    col = [m["names"].index(a) for a in p.names]
    bars, rate = np.asarray(bars[:, col], float), np.asarray(rate[:, col], float)
    n = len(bars) // 24
    close, quote = bars[..., 3], np.nan_to_num(bars[..., 3] * bars[..., 4])
    fill = bars[..., :4].mean(-1)
    # Hodina bez obchodu se nevyplní, zkusí se dalších pět, potom poslední známá cena.
    nxt = pd.DataFrame(fill).bfill(limit=5).to_numpy()[::24][:n]
    last = pd.DataFrame(close).ffill().to_numpy()
    price = np.where(np.isfinite(nxt), nxt, np.vstack([last[:1], last[23::24]])[:n])
    day = quote[:n * 24].reshape(n, 24, -1).sum(1)
    med = np.vstack([np.zeros((1, day.shape[1])), pd.DataFrame(day).rolling(30).median().to_numpy()[:-1]])       # známo o půlnoci
    alive = np.vstack([np.zeros((1, day.shape[1]), bool), day[:-1] > 0])
    paid = np.nancumsum(np.vstack([np.zeros((1, rate.shape[1])), np.nan_to_num(rate)]), 0)
    mine = np.vstack([paid[24 * (np.arange(n - 1) + 1)] - paid[24 * np.arange(n - 1)], np.zeros((1, rate.shape[1]))])
    # Veřejné sazby začínají 17. prosince 2025. Dřívější ojedinělé záznamy jsou jen závěrečné sazby zrušených kontraktů, proto se rozhoduje po mincích.
    own = np.isfinite(rate[:n * 24]).reshape(n, 24, -1).sum(1) >= 12
    index = at[::24][:n]
    row = p.index.get_indexer(index)
    keep = row >= 0
    index, row = index[keep], row[keep]
    price, med, alive, mine, own = price[keep], med[keep], alive[keep], mine[keep], own[keep]
    pay = np.where(own, mine, p.next[row])
    today = pd.Series(np.median(day[-31:-1], 0), p.names)
    b, model = cost(today)
    print("měřeno mincí", len(b), "| náklad pro 100 USD při obratu 0,1 / 1 / 10 milionu:", [round(float(model(q)), 1) for q in (1e5, 1e6, 1e7)], "bp | sazby Krakenu od", index[own.sum(1) > 50][0].date())
    slip = np.where(np.isfinite(med), model(med), 100.0) / 1e4
    return dict(lab=lab, index=index, row=row, price=price, pay=pay, med=np.nan_to_num(med), alive=alive, slip=slip)


def result():
    import cross93 as x
    import neutral94 as v
    k = market()
    lab, index, row, price, pay, med, alive, slip = (k[a] for a in ("lab", "index", "row", "price", "pay", "med", "alive", "slip"))
    p = lab.p
    base = x.evaluate(p, lab.base, x.NORMAL, str(index[0].date()))
    for floor in (1e5, 3e4, 5e5):
        ok = {c: a[row] & alive & (med > floor) for c, a in lab.ok.items()}
        w = v.weights([s[row] for s in lab.s.values()], list(ok.values()), lab.sigma[row], lab.beta[row])
        if floor == 1e5:                            # rozklad: stejné váhy na cenách, financování a nákladech Binance
            bp = p.price(0)[row]
            for label, pr, fu, sl in (("vše Binance, výběr Krakenu", bp, p.next[row], .0005), ("ceny Krakenu, zbytek Binance", price, p.next[row], .0005), ("ceny i financování Krakenu", price, pay, .0005)):
                e = pd.DataFrame(account(w, pr, fu, .0005, sl), index).iloc[31:-2]
                net = e["gross"] + e.fund - e.cost
                print(f"  rozklad {label:30s}", {int(y): round(float((1 + g).prod() - 1), 3) for y, g in net.groupby(net.index.year)})
            out = ~np.any([(np.abs(w[index >= "2026-01-01"]) > 0)], 0).any(0)
            gain = (lab.base[row] * np.nan_to_num(np.vstack([bp[1:] / bp[:-1] - 1, np.zeros((1, bp.shape[1]))])) - lab.base[row] * p.next[row])[index >= "2026-01-01"].sum(0)
            print("  rok 2026 na Binance: hrubý příspěvek mincí, které na Krakenu vybrat nejdou", round(float(gain[out].sum()), 3), "a ostatních", round(float(gain[~out].sum()), 3), "| nejlepší chybějící", {p.names[j]: round(float(gain[j]), 3) for j in np.argsort(-gain * out)[:4]})
        for label, k in (("naměřené", 1), ("dvojnásobné", 2)):
            e = pd.DataFrame(account(w, price, pay, .0005, slip * k), index).iloc[31:-2]
            e["net"] = e["gross"] + e.fund - e.cost
            for start in ("2022-03", "2026-01-01"):
                z = e[start:]
                c = (1 + z.net).cumprod()
                q = pd.concat([z.net, base.net], axis=1, join="inner").corr().iloc[0, 1]
                print(f"obrat>{floor:9,.0f} náklady {label:11s} od {z.index[0]:%Y-%m-%d}: ročně {c.iloc[-1] ** (365.25 / len(z)) - 1:+.3f} Sharpe {z.net.mean() / z.net.std() * 365 ** .5:.2f} propad {(1 - c / c.cummax()).max():.3f} korelace {q:.2f}",
                      "| hrubě", round(z["gross"].mean() * 365, 3), "fin.", round(z.fund.mean() * 365, 3), "náklady", round(z.cost.mean() * 365, 3), "obrat", round(z.turnover.mean(), 3), "| roky", {int(y): round(float((1 + g).prod() - 1), 3) for y, g in z.net.groupby(z.index.year)},
                      "| mincí", round(float(np.any(list(ok.values()), 0)[index >= z.index[0]].sum(1).mean()), 0))
    for start in ("2022-04-22", "2026-01-01"):
        z = base.net[start:]
        print("Binance 94 od", start, "ročně", round((1 + z).prod() ** (365.25 / len(z)) - 1, 3), "propad", round((1 - (1 + z).cumprod() / (1 + z).cumprod().cummax()).max(), 3))


if __name__ == "__main__":
    {"ceny": prices, "knihy": books, "vysledek": result}[sys.argv[1]]()
