"""Learn later exits first. Form final targets using policies fit outside each held block."""
import csv
import json
import numpy as np
import paths134 as p
from paths134 import m,a,ROOT,AGES,NAMES
from recovery131 import solve,predict


def version():
    return dict(p.version(),**{k:m.digest(m.BASE/k) for k in ("liquidate134.py","reports/paths134/input.json")})


def read(name):
    with (ROOT/name).open(newline="") as src:
        return list(csv.DictReader(src))


def verify():
    meta=a.ready94.load(ROOT/"input.json")
    m.check(meta["code"]==p.version() and all(m.digest(ROOT/k)==v for k,v in meta["files"].items()),"Bad paths")
    return meta


def key(r):
    return r["day"],int(r["minute"]),r["asset"]


def panel(rows):
    ids={}
    blocks={day:j for j,days in enumerate(np.array_split(p.h.TRAIN,5)) for day in days}
    for r in rows:
        k=key(r)
        m.check(k[0] in blocks,"Nontraining data")
        ids.setdefault(k,len(ids))
    n=len(ids)
    folds=np.array([blocks[k[0]] for k in ids])
    x=np.zeros((n,len(AGES),len(NAMES)+1))
    w=np.zeros(n)
    expiry=np.zeros(n)
    now=np.zeros((n,len(AGES)))
    available=np.zeros_like(now,dtype=bool)
    scale=np.zeros(n)
    for r in rows:
        i=ids[key(r)]
        j=AGES.index(int(r["age"]))
        m.check(not available[i,j] and (j==0 or available[i,j-1]),"Gap in decisions")
        available[i,j]=True
        x[i,j]=[float(r[col]) for col in NAMES+["held"]]
        now[i,j]=float(r["now"])
        if not j:
            w[i]=float(r["weight"])
            expiry[i]=float(r["expiry"])
            scale[i]=float(r["paid"])*float(r["drop"])
        m.check(expiry[i]==float(r["expiry"]) and scale[i]==float(r["paid"])*float(r["drop"]),"Changed trade")
    m.check((scale>0).all() and (w>0).all(),"Unfilled path")
    return list(ids),folds,x,w,scale,now,expiry,available


def backward(x,w,scale,now,expiry,available,train):
    # Fit on the complement only. Outcomes on the held block never affect any fit.
    continuation=expiry.copy()
    targets=np.full_like(now,np.nan)
    for j in reversed(range(len(AGES))):
        active=available[:,j]
        use=train&active
        y=(now[:,j]-continuation)/scale
        params=solve(x[use,j],y[use],w[use])
        targets[active,j]=y[active]
        sell=active&(predict(params,x[:,j])>0)
        continuation[sell]=now[sell,j]
    return targets


def fit(rows):
    ids,folds,x,w,scale,now,expiry,mask=panel(rows)
    out=np.full_like(now,np.nan)
    for k in range(5):
        held=folds==k
        m.check(held.any(),"Empty test fold")
        targets=backward(x,w,scale,now,expiry,mask,~held)
        out[held]=targets[held]
    m.check(np.array_equal(np.isfinite(out),mask),"Missing continuation")
    models={}
    ledger=[]
    for j,t in enumerate(AGES):
        ix=mask[:,j]
        y=out[ix,j]
        features=x[ix,j]
        weights=w[ix]
        models[str(t)]=dict(delta=solve(features,y,weights),win=solve(features,y>0,weights,True),
                            cases=len(y),prob=float(np.average(y>0,weights=weights)))
        ledger.extend((*ids[i],t,int(folds[i]),out[i,j]) for i in np.flatnonzero(ix))
    return models,ledger


def decision(models,age,features,held):
    m.check(age in AGES and features.shape==(len(NAMES),) and features[0]>0,"Wrong decision")
    params=models[str(age)]
    x=np.r_[features,held/features[0]][None,:]
    delta=float(predict(params["delta"],x)[0])*features[0]
    prob=float(predict(params["win"],x)[0])
    return delta,prob,params["prob"]


def run():
    code=version()
    meta=verify()
    models,ledger=fit(read("training.csv"))
    path=ROOT/"targets.csv"
    m.save_csv(path,"day minute asset age block delta",ledger)
    m.check(len(ledger)==meta["train"] and version()==code,"Incomplete training")
    info=dict(code=code,models=models,sha=m.digest(path))
    m.atomic(ROOT/"fit.json",json.dumps(info,indent=2,allow_nan=False))
    print([(k,v["cases"],round(v["prob"],3)) for k,v in models.items()])


if __name__=="__main__":
    m.lower_priority()
    run()
