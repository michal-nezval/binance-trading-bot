"""Reproduce the policy from archived models and compare with random entry clocks."""
from collections import defaultdict
import math
import numpy as np

from entry_learn import OUT,TIMES,INPUTS,START,SEED,RULES,inputs,results,choose
from exit_learning_audit import read
from market import utc
from report import save_csv

COUNT=10000


def frozen():
    groups=defaultdict(list)
    for r in read(OUT/"models.csv"):
        if r["last_training_day"][:7]>=r["month"] or int(r["days"])<150:
            raise ValueError("Invalid training cutoff")
        groups[r["month"],r["rule"],int(r["slot"])].append(r)
    models=defaultdict(dict)
    for (month,key,slot),rows in groups.items():
        if [r["feature"] for r in rows]!=INPUTS:
            raise ValueError("Unexpected feature order")
        c,s,w=(np.array([float(r[k]) for r in rows]) for k in ("center","scale","weight"))
        if not np.all(s>0) or not np.isfinite([c,s,w]).all():
            raise ValueError("Invalid model")
        models[month,key][slot]=float(rows[0]["intercept"]),c,s,w,float(rows[0]["margin"])
    return models


def verify():
    models=frozen()
    rng=np.random.default_rng(SEED)
    choices=read(OUT/"choices.csv")
    saved={(r["day"],r["rule"]):(r["scheduled_utc"],r["pair"]) for r in choices}
    out={}
    for day,rows in inputs():
        if day<START:
            continue
        date=utc(day)[:10]
        x=np.array([v for _,v in rows])
        indices=[]
        for key in RULES:
            if key=="evening":
                j=5
            elif key=="random":
                j=int(rng.integers(6))
            else:
                j,_=choose(models[date[:7],key],x)
            if saved[date,key]!=(TIMES[j],rows[j][0]):
                raise ValueError("Signal cannot be reproduced")
            indices.append(j)
        out[day]=indices
    if len(choices)!=len(out)*len(RULES):
        raise ValueError("Unexpected number of choices")
    return out


def random_sums(net,months,selected=None,count=COUNT):
    """Uniform independent draws or within-month permutations preserving clock counts."""
    rng=np.random.default_rng(SEED+1)
    totals=np.zeros(count)
    for month in np.unique(months):
        pos=np.flatnonzero(months==month)
        if selected is None:
            picks=rng.integers(0,6,(count,len(pos)))
        else:
            picks=rng.permuted(np.broadcast_to(selected[pos],(count,len(pos))),axis=1)
        totals+=net[pos,picks].sum(axis=1)
    return totals


def run():
    choices=verify()
    outcomes=results()
    rows,years=[],[]
    for market in ("normal","thin"):
        dates=np.array([utc(day)[:7] for day in choices])
        gross=np.array([[outcomes.get((market,d,j),("",0.,0.))[1:] for j in range(6)] for d in choices])
        net=gross[:,:,1]
        uniform=random_sums(net,dates)
        q=np.quantile(uniform,[.05,.5,.95])
        for i,key in enumerate(RULES):
            ids=np.arange(len(dates))
            index=np.array(list(choices.values()))[:,i]
            paid=gross[ids,index,0]
            actual=net[ids,index]
            total=math.fsum(actual)
            shuffled=random_sums(net,dates,index)
            diff=sorted(actual-net[:,-1])
            rows.append([market,key,len(dates),int(sum(paid>0)),int(sum(actual>0)),total,
                         math.fsum(diff),math.fsum(diff[:-3]),*q,float(np.mean(uniform<total)),
                         *np.quantile(shuffled,[.05,.5,.95]),*np.bincount(index,minlength=6)])
            for year in ("2023","2024","2025","2026"):
                subset=np.char.startswith(dates,year)
                years.append([market,key,year,math.fsum(actual[subset]),math.fsum(net[subset,-1])])
            print(market,key,*(round(float(v),3) for v in rows[-1][5:15]),flush=True)
    save_csv(OUT/"random.csv","market rule dates buys wins net delta delta_ex3 uniform05 uniform50 uniform95 "
             "beats_random shuffled05 shuffled50 shuffled95 slot0 slot1 slot2 slot3 slot4 slot5",rows)
    save_csv(OUT/"years.csv","market rule year net evening_net",years)


if __name__=="__main__":
    run()
