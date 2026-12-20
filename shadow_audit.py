"""Batch checks of daily updates and a matched-frequency random selection benchmark."""
import csv
import math
from collections import defaultdict
from datetime import date,timedelta

import numpy as np

from market import utc
from shadow_learning import OUT,START,DAY,STAKE,inputs,results,expand,TIMES,RULES,save_csv


def load(name):
    with (OUT/name).open(encoding="utf-8-sig",newline="") as file:
        return list(csv.DictReader(file))


def check(ok):
    if not ok:
        raise ValueError("Shadow-learning reconciliation failed")


def batch(days,x,y,today):
    # Independent weighted batch solution, centering the intercept explicitly.
    check(len(days)>0 and max(days)<today)
    weights=.5**((today-days)/DAY/180)
    weights/=weights.sum()
    center=weights@x
    mean=weights@y
    z=x-center
    w=np.linalg.solve(z.T@(weights[:,None]*z)+.1*np.eye(x.shape[1]),z.T@(weights*(y-mean)))
    return mean-center@w,w


def audit():
    observations=list(inputs())
    lookup=results()
    days=np.array([t for t,_ in observations])
    raw=np.array([[v for a,v in row] for t,row in observations])
    history=raw[days<START].reshape(-1,raw.shape[-1])
    center=history.mean(0)
    scale=history.std(0).clip(1e-8)
    designs={k:np.stack([expand(x,[a for a,_ in row],center,scale,k)
                         for x,(_,row) in zip(raw,observations)]) for k in (False,True)}
    targets=np.full(raw.shape[:2],np.nan)
    for i,(t,row) in enumerate(observations):
        for j,(asset,_) in enumerate(row):
            _,paid,pnl=lookup.get(("normal",t,j),(asset,0.,0.))
            if paid:
                targets[i,j]=pnl/STAKE
    forecasts=defaultdict(list)
    for r in load("forecasts.csv"):
        forecasts[r["rule"],r["day"]].append(r)
    records=load("daily.csv")
    daily={(r["market"],r["rule"],r["day"]):r for r in records}
    check(len(daily)==len(records)==int((days>=START).sum())*2*len(RULES))
    audit_rows=[]
    for rule in RULES:
        eligible=(days[:,None]<START)&np.isfinite(targets)
        fitted=0
        last_month=""
        for i in np.flatnonzero(days>=START):
            t=days[i]
            d=utc(int(t))[:10]
            j=5 if rule=="evening" else None
            if rule not in ("cash","evening"):
                points=forecasts.pop((rule,d))
                check(tuple(p["planned_utc"] for p in points)==TIMES)
                check(all(int(p["observations"])==eligible.sum() and p["trained_through"]<d for p in points))
                scores=[float(p["expected_usdt"]) for p in points]
                if last_month!=d[:7] or i==len(days)-1:
                    design=designs[rule in ("interactions","cross_frozen","cross_own")]
                    ids,slots=np.nonzero(eligible)
                    offset,w=batch(days[ids],design[ids,slots],targets[ids,slots],t)
                    check(np.allclose((offset+design[i]@w)*STAKE,scores,atol=1e-8,rtol=0))
                    last_month=d[:7]
                    fitted+=1
                j=next((k for k,value in enumerate(scores) if value>0),None)
                check(all(int(p["chosen"])==int(k==j) for k,p in enumerate(points)))
                if rule in ("own","cross_own") and j is not None:
                    eligible[i,j]=np.isfinite(targets[i,j])
                elif rule in ("all","interactions"):
                    eligible[i]=np.isfinite(targets[i])
            for mode in ("normal","thin"):
                saved=daily[mode,rule,d]
                check(saved["planned_utc"]==("" if j is None else TIMES[j]))
                _,paid,pnl=lookup.get((mode,t,j),("",0.,0.))
                check(paid==float(saved["paid"]) and pnl==float(saved["net_usdt"]))
        audit_rows.append([rule,fitted,int(eligible.sum()) if fitted else 0])
    check(not forecasts)
    for s in load("summary.csv"):
        panel=[r for r in records if r["rule"]==s["rule"] and r["market"]==s["market"]
               and (s["period"]=="full" or (r["day"]<"2025")== (s["period"]=="early"))]
        checks=defaultdict(list)
        for r in panel:
            d=date.fromisoformat(r["day"])
            checks[d-timedelta(days=d.weekday())].append(r)
        weeks=[w for w in checks.values() if len(w)==7]
        check(len(weeks)==int(s["weeks"]) and sum(sum(float(r["net_usdt"]) for r in w)>0
              for w in weeks)==int(s["positive"]))
        check(abs(math.fsum(float(r["net_usdt"]) for r in panel)-float(s["net_usdt"]))<1e-7)
    save_csv(OUT/"audit.csv","rule fits_checked total_training_labels",audit_rows)
    return observations,lookup,records


def compare(observations,lookup,records):
    # Match the number of filled trades per month, time slot and asset without replacement.
    # Descriptive reference only. The matched counts are known only after the month ends.
    rng=np.random.default_rng(20261219)
    out=[]
    for mode in ("normal","thin"):
        pool=defaultdict(list)
        for day,row in observations:
            if day<START:
                continue
            for i,(asset,_) in enumerate(row):
                _,paid,net=lookup.get((mode,day,i),(asset,0.,0.))
                if paid>0:
                    pool[utc(day)[:7],TIMES[i],asset].append(net)
        for rule in ("frozen","own","interactions","cross_own","cross_frozen"):
            trades=[r for r in records if r["market"]==mode and r["rule"]==rule and float(r["paid"])>0]
            blocks=defaultdict(int)
            for r in trades:
                blocks[r["day"][:7],r["planned_utc"],r["asset"]]+=1
            random=np.zeros(5000)
            fixed=0
            for key,n in sorted(blocks.items()):
                values=np.array(pool[key])
                check(0<n<=len(values))
                if n==len(values):
                    fixed+=n
                ranks=np.argsort(rng.random((len(random),len(values))),axis=1)[:,:n]
                random+=values[ranks].sum(axis=1)
            net=math.fsum(float(r["net_usdt"]) for r in trades)
            out.append([mode,rule,len(trades),fixed,net,*np.percentile(random,[5,50,95]),float((random<net).mean())])
            print(out[-1])
    save_csv(OUT/"random.csv","market rule trades fixed net_usdt random_p05 random_median random_p95 fraction_lower",out)


if __name__=="__main__":
    compare(*audit())
