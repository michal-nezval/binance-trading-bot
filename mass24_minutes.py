"""Separate, minute-only rebound archive. No order book, no live trading."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import numpy as np

from minute_spot import ROOT, START, END, MINUTE
from regime25_archive import lower_priority
from spot_archive import months
from ws_minutes import ASSETS, RULES, CAPITAL, panel

CACHE = Path("data/mass24/minute-v1")
OUT = Path("reports/learning24/mass")
FEATURES = ("fall", "bounce", "change", "rsi", "volatility", "return15", "return3",
            "turnover", "buyer15", "trades", "buyer1", "relative_volume", "range",
            "btc15", "hour_sin", "hour_cos")
COLUMNS = ("decision", "asset", "closed", "cost", "pnl", "participation", *FEATURES)


def vector(window, btc, minute):
    if window.shape != (15,8) or btc.shape != (15,8):
        raise ValueError("Expected 15 completed candles")
    _, high, low, close, _, volume, trades, buyers = window.T
    changes = np.diff(close)
    floor = min(low[-3:])
    hour = (minute+1)*2*np.pi/1440
    values = [
        100*(1-floor/max(high[:12])), 200*(close[-1]/floor-1),
        500*(close[-1]/close[-2]-1), 2*changes.sum()/max(np.abs(changes).sum(),1e-12),
        500*np.std(np.diff(np.log(close))), 100*(close[-1]/close[0]-1),
        200*(close[-1]/close[-4]-1), np.log1p(volume.sum())-14,
        5*(buyers.sum()/volume.sum()-.5), np.log1p(trades.sum())-8,
        5*(buyers[-1]/volume[-1]-.5), np.log(15*volume[-1]/volume.sum()),
        100*(max(high)/min(low)-1), 100*(btc[-1,3]/btc[0,3]-1),
        np.sin(hour), np.cos(hour)]
    if not np.isfinite(values).all():
        raise ValueError("Malformed candle features")
    return np.clip(values,-5,5)


def examples(day, bars, events):
    from ws_minutes import simulate
    eligible = [0]*len(ASSETS)
    for i, a in events:
        if i < eligible[a]:
            continue
        eligible[a] = i+15
        x = vector(bars[a][i-14:i+1], bars[0][i-14:i+1], i)
        # One independent hypothetical position per setup. A later portfolio
        # replay will impose the shared limits. Preserve unfilled signals, too.
        orders, _, _ = simulate(bars, [(i,a)], RULES[0], CAPITAL, 0)
        if orders:
            order, = orders
            result = [day + order[4]*MINUTE, order[6], order[9], order[10]]
        else:
            result = [0,0,0,0]
        yield [day + (i+1)*MINUTE, a, *result, *x]


def fingerprint(month):
    h = sha256()
    for asset in ASSETS:
        path = ROOT/f"{asset}USDT-1m-{month}.zip"
        digest = sha256(path.read_bytes()).hexdigest()
        if digest != path.with_suffix(".zip.CHECKSUM").read_text().split()[0]:
            raise ValueError(f"Corrupt {path}")
        h.update(digest.encode())
    return h.hexdigest()


def extract(month):
    path = CACHE/(month+".npz")
    digest = fingerprint(month)
    if path.exists():
        with np.load(path,allow_pickle=False) as archive:
            if archive["digest"].item() == digest and tuple(archive["columns"]) == COLUMNS:
                return month, len(archive["rows"]), int(archive["bars"])
    rows = []
    n = 0
    for day, bars, events in panel(month):
        n += sum(len(b) for b in bars)
        rows.extend(examples(day, bars, events[0]))
    rows = np.array(rows,dtype=float).reshape(-1,len(COLUMNS))
    tmp = path.with_suffix(".part")
    with tmp.open("wb") as file:
        np.savez_compressed(file, rows=rows, columns=COLUMNS, digest=digest, bars=n)
    tmp.replace(path)
    return month, len(rows), n


def build():
    lower_priority()
    CACHE.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(max_workers=3,initializer=lower_priority) as pool:
        results = []
        for record in pool.map(extract,months(START,END)):
            results.append(record)
            print(*record,flush=True)
    print("Total",sum(r[1] for r in results),sum(r[2] for r in results))


if __name__ == "__main__":
    build()
