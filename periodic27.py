"""Continuous 15-minute decisions with a flat option. All trades are hypothetical."""
import os
if __name__=="__main__":
    for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[k]="1"
from pathlib import Path
import json
import numpy as np

from periodic27_data import (ROOT,SOURCE,HORIZONS,NAMES,ASSETS,STEP,digest,utc,stamp,lower_priority)
from ws_paper import CAPITAL,LIMIT,FEE,BUFFER
from report import atomic,save_csv

OUT = Path("reports/periodic27")
YEARS = (2024,2025,2026)
STOP = .03
PARAMS = dict(objective="regression",learning_rate=.05,num_leaves=12,min_data_in_leaf=800,
              lambda_l2=50.,seed=2700,num_threads=2,deterministic=True,force_col_wise=True,verbosity=-1)


def costs(slip):
    return (1+FEE)*(1+slip),(1-FEE)*(1-slip)


def edge(slip=BUFFER):
    buy,sell = costs(slip)
    return 10000*(buy/sell-1)


def decide(scores,held,stopped=False,timeout=False,slip=BUFFER,allowed=None):
    """Compare gross expected moves. Selling a current position is a separate action."""
    p = np.asarray(scores)
    if p.shape!=(len(ASSETS),) or not np.isfinite(p).all():
        raise ValueError("Incomplete market")
    if held is not None:
        if stopped:
            return "sell",held,"risk"
        if timeout:
            return "sell",held,"time"
        if p[held]<=0:
            return "sell",held,"outlook"
    eligible = np.ones(len(p),bool) if allowed is None else np.asarray(allowed,bool)
    if eligible.shape!=p.shape:
        raise ValueError("Missing eligibility")
    best = int(np.argmax(np.where(eligible,p,-np.inf)))
    if held is None:
        if eligible[best] and p[best]>edge(slip):
            return "buy",best,"edge"
        return "cash",None,"cost"
    if eligible[best] and p[best]-p[held]>edge(slip):
        return "sell",held,"alternative"
    return "hold",held,"positive"


def split(t,x,y,year):
    start = stamp(f"{year}-01-01")
    # Final target uses the open one minute after the longest forecast horizon.
    complete = np.isfinite(x).all(axis=(1,2))
    train = ((t>=stamp(f"{year-2}-01-01")) & (t+max(HORIZONS)*STEP+60000<start) & complete)
    test = (t>=start)&(t<stamp(f"{year+1}-01-01"))
    if not train.any() or not test.any() or not complete[test].all():
        raise ValueError("Missing period or causal input")
    return train[:,None]&np.isfinite(y),test


def train(t,x,y):
    import lightgbm as lgb
    predictions = np.full(y.shape,np.nan)
    results = []
    for year in YEARS:
        fit,test = split(t,x,y,year)
        ds = lgb.Dataset(x[fit],label=np.clip(y[fit],-1000,1000),feature_name=list(NAMES),
                         categorical_feature=["asset"])
        model = lgb.train(PARAMS,ds,num_boost_round=100)
        path = OUT/f"model-{year}.txt"
        model.save_model(str(path))
        restored = lgb.Booster(model_file=str(path))
        check = x[test].reshape(-1,len(NAMES))
        predictions[test] = restored.predict(check,num_threads=2).reshape(-1,len(ASSETS))
        np.testing.assert_allclose(predictions[test][:10].ravel(),model.predict(check[:80]))
        results.append([year,int(fit.sum()),int(test.sum()),int((predictions[test].max(1)>edge()).sum()),digest(path)])
        print(results[-1][:4],flush=True)
    save_csv(OUT/"training.csv","year examples checks above_costs sha256",results)
    return predictions


def replay(t,p,marks,fills,cap=None,slip=BUFFER,delay=1):
    if delay not in (1,3) or np.any(np.diff(t)!=STEP) or not np.isfinite(marks).all():
        raise ValueError("Discontinuous replay or invalid delay")
    buy,sell = costs(slip)
    cash,held,qty,peak,dd = CAPITAL,None,0.,CAPITAL,0.
    entries,exits,curve = [],[],[]
    missed = 0
    for i,now in enumerate(t):
        value = cash+(qty*marks[i,held]*sell if held is not None else 0.)
        peak = max(peak,value)
        dd = max(dd,100*(1-value/peak))
        curve.append(value)
        risk = held is not None and marks[i,held]<=price*(1-STOP)
        timeout = held is not None and cap is not None and now-start>=cap*STEP
        action,a,reason = decide(p[i],held,risk,timeout,slip)
        if action in ("hold","cash"):
            continue
        px,capacity,volume = fills[i,a,0 if delay==1 else 1]
        if volume<=0 or px<=0:
            missed+=1
            continue
        if action=="buy":
            cost = min(cash*LIMIT,.01*capacity*buy)
            if cost<10*buy:
                missed+=1
                continue
            held,price,start = a,px,now
            qty = cost/(buy*price)
            cash -= cost
            entries.append([int(now),ASSETS[a],px,cost,p[i,a],qty*px/volume])
        else:
            proceeds = qty*px*sell
            cash += proceeds
            exits.append([int(start),int(now),ASSETS[a],reason,(now-start)/3600000,price,px,cost,
                          proceeds-cost,qty*px/volume])
            qty,held = 0.,None
    # Open exposure is marked, never forcibly sold at a year or sample boundary.
    end = cash+(qty*fills[-1,held,0 if delay==1 else 1,0]*sell if held is not None else 0.)
    dd = max(dd,100*(1-end/peak))
    return entries,exits,np.r_[curve,end],held,dd,missed


def run():
    lower_priority()
    import lightgbm
    OUT.mkdir(exist_ok=True,parents=True)
    path = ROOT/"history.npz"
    meta = json.loads((ROOT/"history.json").read_text())
    if meta["sha"]!=digest(path) or meta["code"]!=SOURCE or tuple(meta["assets"])!=ASSETS:
        raise ValueError("Rebuild history")
    with np.load(path,allow_pickle=False) as archive:
        if tuple(archive["names"])!=NAMES:
            raise ValueError("Wrong feature schema")
        t,x,y,marks,fills = [archive[k] for k in ("t","x","y","marks","fills")]
    scores = train(t,x,y)
    use = t>=stamp("2024-01-01")
    t,scores,marks,fills = [a[use] for a in (t,scores,marks,fills)]
    np.savez_compressed(OUT/"predictions.npz",t=t,scores=scores)
    table,annual,ledger,orders = [],[],[],[]
    for variant,cap,slip,delay in (("free",None,BUFFER,1),("limit4h",16,BUFFER,1),
                                  ("limit1h",4,BUFFER,1),("late",None,BUFFER,3),("costly",None,.0015,1)):
        buys,tx,curve,held,dd,missed = replay(t,scores,marks,fills,cap,slip,delay)
        ledger.extend([[variant,*r] for r in tx])
        orders.extend([[variant,*r] for r in buys])
        durations = [r[4] for r in tx]
        table.append([variant,len(t),len(buys),len(tx),sum(r[8]>0 for r in tx),curve[-1]-CAPITAL,dd,
                      np.median(durations) if tx else None,max(durations,default=None),
                      sum(r[4]>4 for r in tx),sum(r[0]//86400000!=r[1]//86400000 for r in tx),
                      ASSETS[held] if held is not None else "",missed,sum(r[-1]>.01 for r in buys),
                      sum(r[-1]>.01 for r in tx)])
        for year in YEARS:
            ids = np.flatnonzero((t>=stamp(f"{year}-01-01"))&(t<stamp(f"{year+1}-01-01")))
            annual.append([variant,year,curve[ids[-1]+1]-curve[ids[0]],sum(t[ids[0]]<=r[1]<=t[ids[-1]] for r in tx)])
        print(table[-1],flush=True)
    save_csv(OUT/"summary.csv","policy checks buys exits wins net_usdt marked_dd_pct median_hours max_hours over4h overnight open missed large_buys large_sales",table)
    save_csv(OUT/"annual.csv","policy year net_usdt exits",annual)
    save_csv(OUT/"exits.csv","policy start_ms exit_ms asset reason hours entry_px exit_px cost net share",ledger)
    save_csv(OUT/"entries.csv","policy start_ms asset entry_px cost forecast_bps share",orders)
    meta.update(code_policy=digest(Path(__file__)),params=PARAMS,trees=100,lightgbm=lightgbm.__version__,
                fee=FEE,slip=BUFFER,limit=LIMIT,stop=STOP,horizons=HORIZONS,
                weights={str(y):digest(OUT/f"model-{y}.txt") for y in YEARS})
    atomic(OUT/"manifest.json",json.dumps(meta,indent=2))


if __name__=="__main__":
    run()
