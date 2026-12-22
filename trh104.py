"""Pokus 104: tvorba trhu na perpetualech Krakenu podle ceny ze spotu Binance. Pravidla v PLAN104.md. Jen veřejná data.

    python trh104.py data vyvoj|zkouska
    python trh104.py vysledek vyvoj|zkouska
"""
import concurrent.futures as cf, hashlib, io, json, sys, threading, time, zipfile
from pathlib import Path
import numba
import numpy as np
import pandas as pd
import requests
from data91 import BUCKET

ROOT = Path(__file__).resolve().parent / "data" / "kraken" / "trh"
HISTORY = "https://futures.kraken.com/api/history/v2/market/{}/executions"
SPAN = {"vyvoj": ("2026-01-01", "2026-09-30"), "zkouska": ("2026-10-01", "2026-12-21")}
LOCAL, GATE = threading.local(), threading.Semaphore(8)
DAY = 86_400_000


def session():
    if not hasattr(LOCAL, "s"):
        LOCAL.s = requests.Session()
    return LOCAL.s


def days(kind, count=12, seed=104):
    a, b = SPAN[kind]
    every = pd.date_range(a, b)
    return sorted(every[np.random.default_rng([seed, len(kind)]).choice(len(every), count, replace=False)])


def coins():
    """Kryptoměny z oficiálního seznamu pro EHP se spotem na Binance (seznam uložil nahravac104)."""
    return [tuple(x) for x in json.loads((ROOT / "coins.json").read_text())]


def executions(symbol, day):
    """Obchody dne: čas, cena, množství, směr příjemce (+1 kupuje, −1 prodává), hodnota v USD."""
    out, token, start = [], None, int(day.timestamp() * 1000)
    while True:
        q = dict(sort="asc", since=start, before=start + DAY, count=1000)
        if token:
            q["continuationToken"] = token
        for k in range(7):
            with GATE:
                r = session().get(HISTORY.format(symbol), params=q, timeout=30)
            if r.ok:
                break
            time.sleep(1.5 ** k)
        r.raise_for_status()
        x = r.json()
        for e in x["elements"]:
            v = e["event"]["Execution"]["execution"]
            out.append((v["timestamp"], float(v["price"]), float(v["quantity"]), 1 if v["takerOrder"]["direction"] == "Buy" else -1, float(v["usdValue"])))
        token = x.get("continuationToken")
        if not token or not x["elements"]:
            return np.array(out, float).reshape(-1, 5)


def seconds(pair, day):
    """Zavírací cena každé vteřiny dne na spotu Binance."""
    key = f"data/spot/daily/klines/{pair}/1s/{pair}-1s-{day:%Y-%m-%d}.zip"
    r = session().get(f"{BUCKET}/{key}", timeout=60)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    tag = r.headers.get("ETag", "").strip('"')
    if "-" not in tag and hashlib.md5(r.content).hexdigest() != tag:
        raise ValueError("otisk " + key)
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        x = pd.read_csv(z.open(z.namelist()[0]), header=None, usecols=[0, 4]).to_numpy(float)
    at = x[:, 0] // 1000 if x[0, 0] > 1e14 else x[:, 0]
    out = np.full(86_400, np.nan)
    i = ((at - day.timestamp() * 1000) // 1000).astype(int)
    out[i] = x[:, 1]
    return pd.Series(out).ffill().to_numpy()


def fetch(kind):
    ROOT.mkdir(parents=True, exist_ok=True)
    jobs = [(s, p, d) for d in days(kind) for s, p in coins()]
    print(kind, [f"{d:%m-%d}" for d in days(kind)], "úloh", len(jobs), flush=True)

    def one(job):
        s, p, d = job
        f = ROOT / f"{s}-{d:%Y-%m-%d}.npz"
        if not f.exists():
            e = executions(s, d.tz_localize("UTC") if d.tzinfo is None else d)
            b = seconds(p, d.tz_localize("UTC"))
            if b is None or not len(e):
                b = np.zeros(0) if b is None else b
            np.savez_compressed(f, e=e, b=b.astype(np.float64))
        return 1
    done, bad, t0 = 0, [], time.time()
    with cf.ThreadPoolExecutor(12) as ex:
        futures = {ex.submit(one, j): j for j in jobs}
        for f in cf.as_completed(futures):
            done += 1
            if f.exception():
                bad.append((futures[f][0], str(futures[f][2])[:10], repr(f.exception())[:80]))
            if done % 100 == 0:
                print(done, round(time.time() - t0), "s chyby", len(bad), flush=True)
    print("hotovo", done, "chyby", len(bad), bad[:3])


MAKER, TAKER, CLOSE = .0002, .0005, .0015
SIZE, LIMIT, TOTAL, HOLD = 200.0, 400.0, 10_000.0, 4 * 3_600_000


@numba.njit(cache=True)
def simulate(ts, coin, price, qty, side, b, basis, tick, rate, s, lag, size, limit, total, hold, maker, taker, close):
    """Den obchodů všech mincí v čase. Vrací zisk, počet a objem vyplnění po mincích, zisk po hodinách a zisk 60 s po vyplnění.

    b[mince, vteřina] je cena Binance na konci vteřiny, basis[mince, minuta] poměr cen známý na začátku minuty."""
    m = b.shape[0]
    pos, cash, opened, used, last = np.zeros(m), np.zeros(m), np.zeros(m), np.zeros((m, 2)), np.full((m, 2), -1e18)
    fills, volume, mark, fees = np.zeros(m), np.zeros(m), np.zeros(m), np.zeros(m)
    hours, minute, busy = np.zeros(25), 120, 0.0

    def fair(c, t):
        k = int(t // 1000) - 1 - lag
        return b[c, k] * basis[c, min(int(t // 60000), 1439)] if k >= 0 else np.nan
    for e in range(len(ts) + 1):
        now = ts[e] if e < len(ts) else 86_399_999.0
        while minute * 60000 <= now and minute < 1440:          # jednou za minutu: staré zásoby, financování, součet
            busy, worth = 0.0, 0.0
            for c in range(m):
                if pos[c] != 0:
                    f = fair(c, minute * 60000.0)
                    if minute % 60 == 0 and np.isfinite(rate[c, minute // 60]):
                        cash[c] -= pos[c] * f * rate[c, minute // 60]
                    if minute * 60000 - opened[c] > hold:
                        p = f * (1 - close if pos[c] > 0 else 1 + close)
                        cost = abs(pos[c]) * p * taker
                        cash[c] += pos[c] * p - cost
                        fees[c] += cost
                        pos[c] = 0.0
                    busy += abs(pos[c]) * f
                worth += cash[c] + (pos[c] * fair(c, minute * 60000.0) if pos[c] != 0 else 0.0)
            hours[minute // 60 + (1 if minute % 60 else 0)] = worth
            minute += 1
        if e == len(ts):
            break
        c, t = coin[e], ts[e]
        f = fair(c, t)
        if not np.isfinite(f) or t < 7_200_000:
            continue
        k = 0 if side[e] < 0 else 1                             # cizí prodej plní náš nákup
        quote = np.floor(f * (1 - s) / tick[c]) * tick[c] if k == 0 else np.ceil(f * (1 + s) / tick[c]) * tick[c]
        if (k == 0 and price[e] >= quote - tick[c] / 2) or (k == 1 and price[e] <= quote + tick[c] / 2):
            continue
        if t - last[c, k] > lag * 1000 + 1000:                  # nový pokyn se objeví až po zpoždění
            used[c, k] = 0.0
        d = 1.0 if k == 0 else -1.0
        room = limit / f - d * pos[c]
        if pos[c] * d >= 0:                                     # zásoba by rostla, platí i společný limit
            room = min(room, max(0.0, total - busy) / f)
        q = min(qty[e], size / f - used[c, k], room)
        if q * f < 5:
            continue
        before = pos[c]
        pos[c] += d * q
        cost = q * quote * maker
        cash[c] -= d * q * quote + cost
        fees[c] += cost
        used[c, k] += q
        last[c, k] = t
        busy += (abs(pos[c]) - abs(before)) * f
        fills[c] += 1
        volume[c] += q * quote
        later = fair(c, min(t + 60_000 + (lag + 1) * 1000, 86_399_999.0))
        if np.isfinite(later):
            mark[c] += d * q * (later - quote)
        if before == 0 or before * pos[c] < 0:
            opened[c] = t
        if abs(pos[c]) * f < 1e-6:
            pos[c] = 0.0
    for c in range(m):                                          # na konci dne se vše zavře tržně
        if pos[c] != 0:
            f = fair(c, 86_399_999.0)
            p = f * (1 - close if pos[c] > 0 else 1 + close)
            cost = abs(pos[c]) * p * taker
            cash[c] += pos[c] * p - cost
            fees[c] += cost
    hours[24] = cash.sum()
    return cash, fills, volume, hours, mark, fees


def load(day, lag):
    """Den všech mincí připravený pro simulaci."""
    ticks = {i["symbol"]: float(i["tickSize"]) for i in json.loads((ROOT / "instruments.json").read_text())["instruments"]}
    names = json.loads((ROOT.parent / "names.json").read_text())
    rates, first = np.load(ROOT.parent / "rate.npy", mmap_mode="r"), pd.Timestamp(names["start"])
    where = {v: names["names"].index(k) for k, v in names["symbols"].items()}
    rows, b, basis, rate, used = [], [], [], [], []
    start, hour = day.tz_localize("UTC").timestamp() * 1000, int((day - first) / pd.Timedelta(hours=1))
    for symbol, _ in coins():
        f = ROOT / f"{symbol}-{day:%Y-%m-%d}.npz"
        if not f.exists():
            continue
        with np.load(f) as z:
            e, sec = z["e"], z["b"]
        if len(e) < 10 or len(sec) != 86_400:
            continue
        e = e[np.argsort(e[:, 0], kind="stable")]
        at = e[:, 0] - start
        ratio = pd.Series(e[:, 1] / sec[np.clip((at // 1000).astype(int), 0, 86_399)], at)
        ratio = ratio[np.isfinite(ratio)]
        out, t = np.full(1440, np.nan), ratio.index.to_numpy()
        for k in range(1440):
            i, j = np.searchsorted(t, [k * 60_000 - 7_200_000, k * 60_000 - lag * 1000])
            if j - i >= 5:
                out[k] = np.median(ratio.to_numpy()[i:j])
        out = pd.Series(out).ffill().to_numpy()                 # když se dvě hodiny neobchoduje, platí poslední známý poměr
        c = len(used)
        used.append(symbol)
        b.append(sec)
        basis.append(out)
        rate.append(np.asarray(rates[hour:hour + 24, where[symbol]], float) if symbol in where and hour + 24 <= len(rates) else np.full(24, np.nan))
        rows.append(np.column_stack([at, np.full(len(e), c), e[:, 1:4]]))
    x = np.concatenate(rows)
    x = x[np.argsort(x[:, 0], kind="stable")]
    return used, (x[:, 0], x[:, 1].astype(np.int64), x[:, 2], x[:, 3], x[:, 4], np.array(b), np.array(basis), np.array([ticks[u] for u in used]), np.array(rate))


def result(kind, spreads=(.0005, .001, .002, .004), lags=(2, 5)):
    table, coinwise = [], {}
    for lag in lags:
        for day in days(kind):
            used, data = load(day, lag)
            for s in spreads:
                cash, fills, volume, hours, mark, fees = simulate(*data, s, lag, SIZE, LIMIT, TOTAL, HOLD, MAKER, TAKER, CLOSE)
                path = np.concatenate([[0.0], hours[3:]])
                table.append(dict(lag=lag, s=s * 1e4, den=day, zisk=cash.sum(), vyplneni=fills.sum(), objem=volume.sum(), poplatky=fees.sum(), po60s=(mark.sum() - volume.sum() * MAKER) / max(volume.sum(), 1) * 1e4, propad=(np.maximum.accumulate(path) - path).max(), minci=(fills > 0).sum()))
                coinwise.setdefault((lag, s), []).append(pd.Series(cash, used))
        print("zpoždění", lag, "spočteno", flush=True)
    y = pd.DataFrame(table)
    y.to_csv(ROOT / f"vysledek-{kind}.csv", index=False)
    g = y.groupby(["lag", "s"])
    print(pd.DataFrame(dict(zisk_denne=g.zisk.mean(), nejhorsi=g.zisk.min(), nejlepsi=g.zisk.max(), kladnych=g.zisk.apply(lambda v: (v > 0).sum()), vyplneni=g.vyplneni.mean(), objem=g.objem.mean(), bp_po60s=g.po60s.mean(), propad=g.propad.max(), minci=g.minci.mean())).round(1).to_string())
    for key, v in coinwise.items():
        t = pd.concat(v, axis=1).sum(axis=1).sort_values()
        print("L", key[0], "s", key[1] * 1e4, "součet", round(t.sum(), 1), "| nejlepší", t.tail(4).round(1).to_dict(), "| nejhorší", t.head(3).round(1).to_dict())
    return y


if __name__ == "__main__":
    {"data": fetch, "vysledek": result}[sys.argv[1]](sys.argv[2])
