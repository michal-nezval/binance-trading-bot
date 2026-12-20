"""Fit two past-only outcome models and compare independent, risk-constrained portfolios."""
from pathlib import Path
import json
import numpy as np
from branches74 import (OUT as LABELS,DATES,ASSETS,PLAN,Account,step,eligible,load,
                        UP,CONTROL,utc,stamp,check,compare,read,atomic,digest,save_csv,intervals,
                        lower_priority,TRADE,compare_orders)
from dataset75 import OUT,FEATURES,RULES,sources,DAY,minute
from replay70 import SUMMARY
from winners51 import folds

TARGETS = ("single","advantage")
POLICIES = ("base",*TARGETS)


def fit(t,x,y):
    if (t.ndim!=1 or x.ndim!=2 or y.ndim!=2 or len(t)!=len(x) or len(t)!=len(y) or
        not np.isfinite(x).all() or not np.isfinite(y).all() or not len(t)):
        raise ValueError("Invalid training panel")
    days,slot,n = np.unique(t,return_inverse=True,return_counts=True)
    w = 1./n[slot.reshape(-1)]
    w /= len(days)
    center = w@x
    scale = np.sqrt(w@((x-center)**2))
    scale[scale<1e-10] = 1.
    z = np.clip((x-center)/scale,-4.,4.)
    # Solve both ridge problems in the same design with unpenalized intercepts.
    design = np.column_stack((np.ones(len(z)),z))
    penalty = np.eye(design.shape[1])
    penalty[0,0] = 0.
    beta = np.linalg.solve(design.T@(w[:,None]*design)+penalty,design.T@(w[:,None]*y))
    return center,scale,beta


def predict(model,x):
    center,scale,beta = model
    return np.clip((x-center)/scale,-4.,4.)@beta[1:]+beta[0]


def walk(t,x,y):
    out = np.full(y.shape,np.nan)
    records = []
    for month,start,stop in folds():
        train = t+DAY<start
        use = (t>=start)&(t<stop)
        model = fit(t[train],x[train],y[train])
        out[use] = predict(model,x[use])
        records.append(dict(quarter=month,last_fit=utc(int(t[train].max()))[:10],
                      examples=int(train.sum()),days=len(np.unique(t[train])),test=int(use.sum()),
                      center=model[0].tolist(),scale=model[1].tolist(),beta=model[2].tolist()))
    check(np.isfinite(out[t>=DATES[0]]).all(),"Missing predictions")
    return out,records


def train(method,rows):
    part = [r for r in rows if r["method"]==method]
    t = np.array([stamp(r["decision"][:10]) for r in part],dtype=np.int64)
    x = np.array([[float(r[k]) for k in FEATURES] for r in part])
    y = np.array([[float(r[k]) for k in TARGETS] for r in part])
    output,records = walk(t,x,y)
    forecasts = {}
    for r,f in zip(part,output,strict=True):
        if r["execution"]!="prints":
            continue
        key = r["decision"],r["asset"]
        check(key not in forecasts and np.isfinite(f).all(),"Duplicate or missing forecast")
        forecasts[key] = f
    return forecasts,records


def decide(signals,forecasts):
    scores = {name:np.zeros_like(signals) for name in TARGETS}
    for d,i in np.argwhere(signals.max(2)>0):
        a = int(signals[d,i].argmax())
        key = utc(int(DATES[d])+int(i)*900000),ASSETS[a]
        for name,value in zip(TARGETS,forecasts[key],strict=True):
            if value>0:
                scores[name][d,i,a] = signals[d,i,a]
    return dict(base=signals,**scores)


def simulate(method,s,signals,cache,excluded=()):
    a = Account("USDC",s,excluded)
    for day,scores in zip(DATES,signals,strict=True):
        step(a,int(day),scores,cache,method)
    return a


def main():
    lower_priority()
    meta = json.loads((OUT/"examples.json").read_text())
    check(meta["data"]==digest(OUT/"examples.csv") and meta["sources"]==sources(),"Stale dataset")
    p,cache = load()
    examples = read("examples.csv",OUT)
    baselines = read("branches.csv",LABELS)
    models = {}
    predictions,summaries,orders,days,stats,fixed = [],[],[],[],[],[]
    for method,parent in (("market",CONTROL),("up",UP)):
        forecast,models[method] = train(method,examples)
        predictions.extend([method,*k,*v] for k,v in forecast.items())
        for r in baselines:
            if (r["method"],r["mode"],r["scenario"])!=(method,"actual","normal"):
                continue
            k = r["decision"],r["asset"]
            fixed.append([method,*k,r["single"],r["advantage"],*forecast[k]])
        for s in PLAN["scenarios"]:
            raw,observed = eligible(p,cache,method,s)
            if s=="normal":
                check(len(forecast)==len(observed),"Unexpected normal signals")
            panel = decide(raw,forecast)
            net = {}
            for policy in POLICIES:
                a = simulate(method,s,panel[policy],cache)
                excluded = sorted(a.days,key=a.days.get,reverse=True)[:3]
                reduced = simulate(method,s,panel[policy],cache,excluded)
                row = a.summary(reduced)
                if policy=="base":
                    compare_orders(a.trades,[r for r in read("trades.csv",parent)
                                            if r["method"]==method and r["scenario"]==s])
                summaries.append([method,policy,*row])
                if s=="normal":
                    print(method,policy,*row,flush=True)
                orders.extend([method,policy,*r,*forecast[r[2],r[5]]] for r in a.trades)
                days.extend([method,policy,s,utc(d)[:10],v,reduced.days[d]] for d,v in a.days.items())
                net[policy] = np.array(list(a.days.values()))
            results = [net["advantage"],net["advantage"]-net["base"],net["advantage"]-net["single"]]
            _,ci,n = intervals(np.column_stack([np.ones(len(DATES)),*results]))
            for j,label in enumerate(("net","vs_base","vs_single")):
                stats.append([method,s,label,results[j].sum(),*(len(DATES)*ci[:,j]),n])
    passed = all(row[-1] for row in summaries if row[:2]==["up","advantage"]) and all(
             r[4]>0 for r in stats if r[:2]==["up","normal"])
    save_csv(OUT/"simulation.csv","method policy "+SUMMARY,summaries)
    save_csv(OUT/"trades.csv","method policy "+TRADE+" pred_single pred_advantage",orders)
    save_csv(OUT/"predictions.csv","method decision asset pred_single pred_advantage",predictions)
    save_csv(OUT/"fixed.csv","method decision asset single advantage pred_single pred_advantage",fixed)
    save_csv(OUT/"days.csv","method policy scenario day net replay_ex3",days)
    save_csv(OUT/"intervals.csv","method scenario metric total lo hi draws",stats)
    atomic(OUT/"models.json",json.dumps(models,indent=2))
    files = ("models.json","predictions.csv","simulation.csv","days.csv","trades.csv","fixed.csv","intervals.csv","examples.csv")
    atomic(OUT/"result.json",json.dumps(dict(usdc_stage=bool(passed),spec=RULES,code=digest(Path(__file__)),
        files={f:digest(OUT/f) for f in files}),indent=2))


if __name__=="__main__":
    main()
