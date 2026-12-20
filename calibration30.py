"""Audit frozen model 27 over identical dates. No new fits or tuning."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import numpy as np

from periodic27 import (ROOT, OUT as MODELS, SOURCE, ASSETS, STEP, NAMES, digest,
                        lower_priority, stamp, save_csv, atomic, replay, CAPITAL, edge)
from periodic27_data import indicators, LOOKBACK, targets
from hour29 import usdc_month
from spot_archive import months, DAY
import usdc28

OUT = Path("reports/calibration30")
YEARS = (2025,2026)
START,END = stamp("2025-01-01"),stamp("2026-12-01")


def features(bars):
    # Signal i sees bars through i-1 only.
    return np.concatenate([indicators(bars[i-LOOKBACK:min(i+4096,len(bars))-1])
                           for i in range(LOOKBACK,len(bars),4096)])


def panel(q):
    if q=="USDT":
        with np.load(ROOT/"history.npz",allow_pickle=False) as data:
            use = (data["t"]>=START)&(data["t"]<END)
            return tuple(data[k][use] for k in ("t","x","marks","fills"))
    if q!="USDC":
        raise ValueError(q)
    with ProcessPoolExecutor(2,initializer=lower_priority) as pool:
        blocks = list(pool.map(usdc_month,months("2024-12",usdc28.END)))
    t,b,f = (np.concatenate(a) for a in zip(*blocks))
    i = np.searchsorted(t,START)
    return t[i:],features(b[i-LOOKBACK:]),b[i-1:-1,:,3],f[i:]


def predict(t,x,hashes):
    import lightgbm as lgb
    result = np.full(x.shape[:2],np.nan)
    for year in YEARS:
        path = MODELS/f"model-{year}.txt"
        if digest(path)!=hashes[str(year)]:
            raise ValueError("Changed weights")
        model = lgb.Booster(model_file=str(path))
        if tuple(model.feature_name())!=NAMES:
            raise ValueError("Feature mismatch")
        use = (t>=stamp(f"{year}-01-01"))&(t<stamp(f"{year+1}-01-01"))
        result[use] = model.predict(x[use].reshape(-1,len(NAMES)),num_threads=2).reshape(-1,len(ASSETS))
    if not np.isfinite(result).all():
        raise ValueError("Incomplete predictions")
    return result


def analyze(q,t,x,p,f):
    # Descriptive only. Observations overlap. Never discard trades for future missingness.
    y = targets(f)
    i = np.arange(len(t))
    best = np.argmax(p,axis=1)
    forecast,actual = p[i,best],y[i,best]
    vol = x[:,:,NAMES.index("vol4h")]
    turnover = x[:,:,NAMES.index("volume")]
    high = vol[i,best]>np.median(vol,axis=1)
    liquid = turnover[i,best]>np.median(turnover,axis=1)
    rows = []
    selected = forecast>edge()
    for year in (*YEARS,"all"):
        period = np.ones(len(i),bool) if year=="all" else (
            (t>=stamp(f"{year}-01-01"))&(t<stamp(f"{year+1}-01-01")))
        for label,mask in (("top",selected),("higher_vol",selected&high),
                           ("lower_vol",selected&~high),("higher_turnover",selected&liquid),
                           ("lower_turnover",selected&~liquid)):
            candidates = period & mask
            valid = candidates & np.isfinite(actual)
            complete = valid & np.isfinite(y).all(1)
            def avg(a):
                return float(np.mean(a)) if len(a) else None
            rows.append([q,year,label,int(candidates.sum()),int(valid.sum()),
                len(np.unique(t[valid]//DAY)),avg(forecast[valid]),avg(actual[valid]),
                int(complete.sum()),avg(actual[complete]-y[complete].mean(1))])
    return rows


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    meta = json.loads((MODELS/"manifest.json").read_text())
    if (meta["sha"]!=digest(ROOT/"history.npz") or meta["code"]!=SOURCE
            or meta["code_policy"]!=digest(Path("periodic27.py")) or tuple(meta["assets"])!=ASSETS):
        raise ValueError("Model inputs changed")
    calibration,summary = [],[]
    for q in ("USDT","USDC"):
        t,x,m,f = panel(q)
        if not np.array_equal(t,np.arange(START,END,STEP)) or not np.isfinite(x).all():
            raise ValueError("Incomplete grid")
        p = predict(t,x,meta["weights"])
        if q=="USDT":
            with np.load(MODELS/"predictions.npz",allow_pickle=False) as original:
                use = (original["t"]>=START)&(original["t"]<END)
                np.testing.assert_array_equal(original["t"][use],t)
                np.testing.assert_allclose(original["scores"][use],p,atol=1e-8,rtol=0)
        rows = analyze(q,t,x,p,f)
        calibration.extend(rows)
        buys,tx,curve,held,dd,missed = replay(t,p,m,f)
        summary.append([q,len(t),len(buys),len(tx),curve[-1]-CAPITAL,dd,missed,
                        sum(b[-1]>.01 for b in buys),sum(r[-1]>.01 for r in tx),
                        ASSETS[held] if held is not None else ""])
        print(rows[0],rows[5],rows[10],summary[-1],sep="\n",flush=True)
    save_csv(OUT/"forecast.csv","quote year selection candidates valid days forecast_bp observed_bp full_panels excess_vs_basket_bp",calibration)
    save_csv(OUT/"simulation.csv","quote checks buys exits net dd_pct missed over_1pct_buys over_1pct_sales open",summary)
    atomic(OUT/"inputs.json",json.dumps(dict(edge_bp=edge(),models=meta["weights"],history=meta["sha"],
        usdc=digest(usdc28.ROOT/"manifest.json"),sources={s:digest(Path(s)) for s in
        ("calibration30.py","periodic27_data.py","periodic27.py","hour29.py","usdc28.py")}),indent=2))


if __name__=="__main__":
    main()
