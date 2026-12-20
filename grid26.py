"""Re-evaluate eight spot pairs every 15 minutes. Simulation only."""
import os
if __name__ in ("__main__","__mp_main__"):
    for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[k]="1"
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from grid26_data import ROOT,ASSETS,NAMES,SLOTS,fingerprint
from waves26 import (prepare_month,months,DAY,utc,stamp,MINUTE,swing,FRICTION,CAPITAL,
                     stats,save_csv,atomic,lower_priority)

OUT = Path("reports/regime26/grid")
YEARS = (2024,2025,2026)
PARAMS = dict(objective="regression",learning_rate=.05,num_leaves=12,min_data_in_leaf=500,
              lambda_l2=50.,seed=2600,num_threads=2,deterministic=True,force_col_wise=True,verbosity=-1)


def load(info):
    features,labels = [],[]
    if info["code"]!=fingerprint() or tuple(info["assets"])!=ASSETS:
        raise ValueError("Regenerate grid")
    for m,h in info["files"].items():
        file = ROOT/(m+".npz")
        if sha256(file.read_bytes()).hexdigest()!=h:
            raise ValueError("Grid data changed")
        with np.load(file,allow_pickle=False) as archive:
            if tuple(archive["names"])!=NAMES:
                raise ValueError("Incompatible inputs")
            features.append(archive["x"])
            labels.append(archive["labels"])
    x,y = np.vstack(features),np.vstack(labels)
    if not np.isfinite(y).all() or len(y)!=len(x) or np.any(y[:,3]>=1440):
        raise ValueError("Bad intraday targets")
    np.testing.assert_array_equal(x[:,-1],y[:,2])
    return x,y


def splits(labels,year):
    # A complete calendar year per independent model. Even the last target is closed.
    times = labels[:,0]
    groups = []
    for yr in (year-2,year-1,year):
        start,stop = stamp(f"{yr}-01-01"),stamp(f"{yr+1}-01-01")
        ids = np.flatnonzero((times>=start)&(times<stop))
        if not len(ids) or np.any(times[ids]+labels[ids,3]*MINUTE>=stop):
            raise ValueError("Invalid training or test period")
        groups.append(ids)
    return groups


def rank(keys,scores):
    """No entry, exit or outcome inputs. Sort simultaneous signals by predicted net return."""
    if keys.shape!=(len(scores),3) or not np.isfinite(scores).all():
        raise ValueError("Bad score alignment")
    by_day = defaultdict(list)
    for i in np.flatnonzero(scores>0):
        d,t,a = map(int,keys[i])
        by_day[d].append((t-1,-float(scores[i]),a))
    return {d:[(i,a) for i,_,a in sorted(candidates)] for d,candidates in by_day.items()}


def evaluate(dest,forecasts,keys,info):
    plans = {name:rank(keys,p) for name,p in forecasts.items()}
    active = {utc(d)[:7] for plan in plans.values() for d in plan}
    print("positive scores",[(name,int(sum(p>0))) for name,p in forecasts.items()],flush=True)
    bad = set(info["bad"])
    with ProcessPoolExecutor(2,initializer=lower_priority) as pool:
        state = {}
        daily,ledger = [],[]
        jobs = [(m,bad) for m in sorted(active)]
        results = pool.map(prepare_month,jobs)
        for m in months("2024-01","2027-01"):
            panel = None
            start = stamp(m+"-01")
            if m in active:
                base,panel,_ = next(results)
                with np.load(ROOT/(m+".npz"),allow_pickle=False) as a:
                    if start!=base or a["source"].item()!=sha256(panel.tobytes()).hexdigest():
                        raise ValueError("Candles changed during replay")
            for d in sorted(set(int(t) for t in keys[(keys[:,0]>=start)&(keys[:,0]<start+31*DAY),0]
                                if utc(t)[:7]==m)):
                date = utc(d)[:10]
                for name,plan in plans.items():
                    events = plan.get(d,[])
                    for mode,rule in FRICTION.items():
                        key = (name,"swing",mode)
                        cash,ready = state.get(key,(CAPITAL,d))
                        orders,balance,until = swing(panel[:,(d-start)//DAY] if events else None,
                                                     events,rule,cash,(ready-d)//MINUTE)
                        state[key] = balance,d+until*MINUTE
                        ledger.extend([[date,*key,*o] for o in orders])
                        daily.append([date,*key,len(events),len(orders),balance-cash])
    header = "period setup horizon costs days active_days trades wins gross net bps_by_cost without_best_day closed_dd_pct participation_over_1pct"
    summary = []
    for phase,lo,hi in (("all","2024","2027"),("2024","2024","2025"),("2025","2025","2026"),
                        ("2026","2026","2027"),("recent","2026-11","2027")):
        summary.extend([[phase,*row] for row in stats([r for r in daily if lo<=r[0]<hi],
                                                     [r for r in ledger if lo<=r[0]<hi])])
    save_csv(dest/"summary.csv",header,summary)
    save_csv(dest/"days.csv","day setup horizon costs events trades net",daily)
    save_csv(dest/"trades.csv","day setup horizon costs asset signal_min entry_min decision_min exit_min reason cost proceeds gross net participation",ledger)


def run():
    lower_priority()
    import lightgbm as lgb
    info = json.loads((ROOT/"manifest.json").read_text())
    x,y = load(info)
    meta = dict(info=info,params=PARAMS,trees=100,lightgbm=lgb.__version__,
                code=sha256(Path(__file__).read_bytes()).hexdigest(),years=YEARS)
    raw = json.dumps(meta,sort_keys=True,indent=2)
    dest = OUT/sha256(raw.encode()).hexdigest()[:16]
    dest.mkdir(parents=True,exist_ok=True)
    print(dest,len(x),flush=True)
    keys,values,metrics = [],[],[]
    models = {}
    for year in YEARS:
        first,second,check = splits(y,year)
        pred = []
        for yr,train in ((year-2,first),(year-1,second)):
            if yr not in models:
                train_data = lgb.Dataset(x[train],label=np.clip(y[train,-1],-1000,1000),
                                         feature_name=list(NAMES),categorical_feature=["asset"])
                model = lgb.train(PARAMS,train_data,num_boost_round=meta["trees"])
                path = dest/f"fit-{yr}.txt"
                model.save_model(str(path))
                models[yr] = lgb.Booster(model_file=str(path))
                np.testing.assert_allclose(model.predict(x[train[:50]]),models[yr].predict(x[train[:50]],num_threads=2))
            pred.append(models[yr].predict(x[check],num_threads=2))
        vals = np.column_stack((np.mean(pred,axis=0),np.minimum(*pred)))
        truth = y[check,-1]
        mean = y[np.concatenate((first,second)),-1].mean()
        metrics.append([year,len(first),len(second),len(check),np.sqrt(np.mean((truth-mean)**2)),
                        np.sqrt(np.mean((truth-vals[:,0])**2)),int(sum(vals[:,0]>0)),int(sum(vals[:,1]>0))])
        keys.append(y[check,:3].astype(np.int64))
        values.append(vals)
        print(metrics[-1],flush=True)
    save_csv(dest/"metrics.csv","year train1 train2 check mean_rmse model_rmse positive both_positive",metrics)
    keys,values = np.vstack(keys),np.vstack(values)
    np.savez_compressed(dest/"predictions.npz",keys=keys,mean=values[:,0],minimum=values[:,1])
    evaluate(dest,{"average":values[:,0],"agreement":values[:,1]},keys,info)
    atomic(dest/"manifest.json",raw)
    print("verified",dest,flush=True)


if __name__=="__main__":
    run()
