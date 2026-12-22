"""Expanding timing predictions with a full-day purge and same-sample comparisons."""
from collections import Counter
import csv
from datetime import date,timedelta
import json
import numpy as np
import corpus150 as c
from corpus150 import m,tr,ROOT,DAYS,CAP,LOAD

METHODS=("approx","exact","flow")
STEP=28


def version():
    return dict(c.version(),**{k:m.digest(m.BASE/k) for k in ("train150.py","reports/prints150/input.json")})


def read(name):
    with (ROOT/name).open(newline="") as src:
        return list(csv.DictReader(src))


def corpus():
    meta=LOAD(ROOT/"input.json")
    m.check(meta["code"]==c.version() and meta["sha"]==m.digest(ROOT/"corpus.csv"),"Changed corpus")
    items=read("corpus.csv")
    keys=[(r["day"],int(r["minute"]),r["asset"]) for r in items]
    m.check(keys==sorted(set(keys)) and len(items)==meta["seed"]+meta["recent"],"Invalid chronology")
    return items


def split(rows,days):
    boundary=(date.fromisoformat(days[0])-timedelta(days=1)).isoformat()
    train=[i for i,r in enumerate(rows) if r["day"]<boundary]
    test=[i for i,r in enumerate(rows) if r["day"] in days]
    m.check(len({rows[i]["day"] for i in train})>=60,"Insufficient training")
    return np.array(train,dtype=int),np.array(test,dtype=int)


def weights(dates):
    counts=Counter(dates)
    return np.array([1/counts[d] for d in dates])


def targets(rows,prefix):
    return np.array([(float(r[prefix+"early"])-float(r[prefix+"wait"]))/(CAP*float(r["drop"])) for r in rows])


def train(rows):
    x=np.array([[float(r[k]) for k in c.NAMES] for r in rows])
    y=targets(rows,"")
    approx=targets(rows,"proxy_")
    results=[]
    fits={}
    for start in range(0,len(DAYS),STEP):
        days=DAYS[start:start+STEP]
        used,held=split(rows,days)
        w=weights([rows[i]["day"] for i in used])
        params=fits[days[0]]=dict(last=rows[used[-1]]["day"],n=len(used),n_test=len(held),days=round(w.sum()))
        outputs=[]
        for method in METHODS:
            z=x if method=="flow" else x[:,:len(tr.NAMES)]
            target=approx if method=="approx" else y
            values=target[used]
            fitted=dict(delta=tr.model.solve(z[used],values,w),prob=tr.model.solve(z[used],values>0,w,True))
            params[method]=fitted
            outputs.extend(tr.model.predict(fitted[k],z[held]) for k in ("delta","prob"))
        params["frequency"]=float(np.average(y[used]>0,weights=w))
        for j,i in enumerate(held):
            row=rows[i]
            results.append((row["day"],int(row["minute"]),row["asset"],days[0],params["frequency"],
                            *(v[j] for v in outputs),y[i],approx[i]))
    m.check(len(results)==sum(r["day"]>=DAYS[0] for r in rows),"Lost forecasts")
    return fits,results


def evaluate(rows):
    dates=[r["day"] for r in rows]
    w=weights(dates)
    col=lambda name:np.array([float(r[name]) for r in rows])
    y=col("target")
    mean=lambda v:float(np.average(v,weights=w))
    stats=dict(n=len(y),days=len(set(dates)),zero=mean(y**2),base=mean((col("base")-(y>0))**2),
               disagree=int((col("proxy")*y<0).sum()),ties=int((y==0).sum()))
    for method in METHODS:
        pred,prob=col(method),col(method+"_p")
        fast=pred>0
        stats[method]=dict(mse=mean((pred-y)**2),brier=mean((prob-(y>0))**2),early=int(fast.sum()),
                            helped=int((fast&(y>0)).sum()),hurt=int((fast&(y<0)).sum()))
    return stats


def run():
    code=version()
    rows=corpus()
    fits,output=train(rows)
    columns="day minute asset origin base "+" ".join(k+" "+k+"_p" for k in METHODS)+" target proxy"
    m.check(len(set(columns.split()))==len(columns.split()),"Column collision")
    m.save_csv(ROOT/"predictions.csv",columns,output)
    stats=evaluate(read("predictions.csv"))
    m.check(code==version(),"Model changed")
    m.atomic(ROOT/"fit.json",json.dumps(dict(code=code,sha=m.digest(ROOT/"predictions.csv"),fits=fits,
                                            accuracy=stats),indent=2,allow_nan=False))
    print(len(fits),stats,flush=True)


if __name__=="__main__":
    m.lower_priority()
    run()
