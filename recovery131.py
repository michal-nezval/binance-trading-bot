"""Learn the fraction of a decline recovered, separating move size from shape."""
import csv
import json
from collections import Counter
import numpy as np
import history119 as h
import rebound103 as r
import score129 as s
from score129 import m,a,o
from learn106 import sigmoid

ROOT=m.BASE/"reports/recovery131"
TRAIN=h.DAYS[:h.DAYS.index("2025-06-28")]
TEST=h.DAYS[len(TRAIN)+1:]
NAMES="last5 last1 low variation market market5 dispersion btc pressure pressure_shift turnover".split()
_,_,BUY,SELL=o.f.rates("normal")
COST=BUY/SELL-1


def version():
    return dict(h.version(),**{k:m.digest(m.BASE/k) for k in ("plan131.json","recovery131.py",
        "rebound103.py","score129.py","learn106.py","positions95.py","account95.py",
        "reports/events107/inventory.json","reports/shocks104/result.json","reports/shocks104/audit.json")})


def events(raw,level):
    m.check(raw.shape==(1440,8,8) and level in (.005,.01,.03),"Event input")
    price=raw[4:1335:5,:,3]
    active=raw[:1335,:,5].reshape(-1,5,8).sum(1)>0
    eligible=(price[3:]<=price[:-3]*(1-level))&active[3:]&active[:-3]
    for j in np.flatnonzero(eligible.sum(1)>=4):
        ret=price[j+3]/price[j]-1
        yield int(5*(j+4)),int(np.argmin(np.where(eligible[j],ret,np.inf)))


def features(prefix,k):
    close=prefix[-16:,:,3]
    change=close[-1]/close[0]-1.
    drop=-change[k]
    last=close[-1]/close[-6]-1.
    x=prefix[-15:,k]
    m.check(drop>0 and len(close)==16 and x[-5:,5].sum()>0,"Bad prefix")
    def pressure(v):
        return (2*v[:,7].sum()-v[:,5].sum())/(1+v[:,5].sum())
    short=pressure(x[-5:])
    scaled=[last[k],close[-1,k]/close[-2,k]-1,close[-1,k]/x[:,2].min()-1,
            np.abs(np.diff(close[:,k])).sum()/close[0,k],np.median(change),np.median(last),
            change.std(),change[0]]
    shape=np.r_[np.array(scaled)/drop,short,short-pressure(x[:-5]),
                np.log((1+x[-5:,5].sum()/5)/(1+x[:-5,5].sum()/10))]
    m.check(len(shape)==len(NAMES) and np.isfinite(shape).all(),"Shape mismatch")
    return drop,shape


def source():
    meta=a.ready94.load(m.BASE/"reports/events107/inventory.json")
    path=m.BASE/"reports/events107/events.csv"
    m.check(meta["source"]==m.digest(h.archive.ROOT/"signals.json") and
            meta["digest"]==m.digest(path),"Wrong event ledger")
    with path.open(newline="") as src:
        return {(v["day"],int(v["level"])):(int(v["minute"]),m.ASSETS.index(v["asset"]))
                for v in csv.DictReader(src) if v["day"] in TEST and int(v["level"])!=2}


def samples():
    files=a.ready94.load(h.archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    first=source()
    tr,te=[],[]
    for month in sorted({d[:7] for d in h.DAYS}):
        days=[d for d in h.DAYS if d[:7]==month]
        panel=h.load_month(month,days,files,verified)
        for day,x in zip(days,panel,strict=True):
            if day not in TRAIN and day not in TEST:
                continue
            train=day in TRAIN
            signals=list(events(x,.005 if train else .01))
            if not train:
                deep=next(events(x,.03),None)
                m.check(deep==first.get((day,3)) and next(iter(signals),None)==first.get((day,1))
                        and (deep is None or deep in signals),"Calendar differs from 107")
            markets={}
            for t,k in signals:
                scale,z=features(x[:t],k)
                entry=(day,t,m.ASSETS[k],scale,*z)
                if train:
                    if k not in markets:
                        markets[k]=r.minutes(x[:,k])
                    tx=s.q.order(markets[k],t//5,o.f.TICKET,"normal",s.hold,False)
                    tr.append((*entry,tx.paid if tx else 0.,tx.gross if tx else 0.,tx.net if tx else 0.,
                               int(tx is not None and tx.left>0)))
                else:
                    te.append((*entry,int((t,k)==deep)))
        if month.endswith(("01","07")):
            print(month,len(tr),len(te),flush=True)
    return tr,te


def solve(x,y,w,binary=False):
    m.check(np.isfinite(x).all() and (w>0).all() and np.isfinite(y).all(),"Bad fit")
    mean=np.average(x,axis=0,weights=w)
    sd=np.sqrt(np.average((x-mean)**2,axis=0,weights=w))
    sd=np.where(sd>1e-10,sd,1.)
    z=np.column_stack((np.ones(len(y)),(x-mean)/sd))
    w=w/w.sum()
    penalty=np.eye(z.shape[1])*.2
    penalty[0,0]=0
    b=np.zeros(z.shape[1])
    if not binary:
        b=np.linalg.solve(z.T@(w[:,None]*z)+penalty,z.T@(w*y))
    else:
        for i in range(60):
            p=sigmoid(z@b)
            grad=z.T@(w*(p-y))+penalty@b
            if np.max(np.abs(grad))<1e-10:
                break
            b-=np.linalg.solve(z.T@((w*p*(1-p))[:,None]*z)+penalty,grad)
        else:
            raise ValueError("No convergence")
    return dict(mean=mean.tolist(),sd=sd.tolist(),coef=b.tolist(),binary=binary)


def predict(model,x):
    z=(x-model["mean"])/model["sd"]
    score=model["coef"][0]+z@model["coef"][1:]
    return sigmoid(score) if model["binary"] else score


def fit(rows):
    m.check(all(r[0] in TRAIN for r in rows),"Training leaks into test")
    counts=Counter(r[0] for r in rows)
    kept=[r for r in rows if r[-4]>0]
    filled=Counter(r[0] for r in kept)
    scale=np.array([r[3] for r in kept])
    x=np.array([r[4:-4] for r in kept])
    paid,gross,net=np.array([r[-4:-1] for r in kept]).T
    target=gross*BUY/paid/scale
    np.testing.assert_allclose((1+target*scale)*SELL/BUY-1,net/paid,atol=1e-9)
    w=paid/np.array([counts[r[0]] for r in kept])
    weights=np.array([1./filled[r[0]] for r in kept])
    models={}
    for arm,j in (("shape",len(NAMES)),("size",0)):
        features=x[:,:j]
        models[arm]=dict(gross=solve(features,target,w),
                         win=solve(np.column_stack((features,COST/scale)),net>0,weights,True))
    return models


def forecasts(rows,models):
    scale=np.array([r[3] for r in rows])
    result=[]
    for arm,j in (("shape",len(NAMES)),("size",0)):
        x=np.array([r[4:-1] for r in rows])[:,:j]
        gross=predict(models[arm]["gross"],x)*scale
        net=(1+gross)*SELL/BUY-1
        prob=predict(models[arm]["win"],np.column_stack((x,COST/scale)))
        m.check(np.isfinite([net,prob]).all(),"Invalid estimates")
        result.extend((net,prob))
    return [(*r,*v) for r,v in zip(rows,zip(*result),strict=True)]


def run():
    code=version()
    m.check(tuple(a.DAYS)==TEST and len(TRAIN)==453 and len(TEST)==539,"Split mismatch")
    tr,te=samples()
    model=fit(tr)
    scores=forecasts(te,model)
    ROOT.mkdir(exist_ok=True,parents=True)
    cols="day minute asset drop "+" ".join(NAMES)
    m.save_csv(ROOT/"training.csv",cols+" paid gross net residual",tr)
    m.save_csv(ROOT/"scores.csv",cols+" deep shape p_shape size p_size",scores)
    info=dict(code=code,models=model,train=len(tr),days=len(set(r[0] for r in tr)),missed=sum(r[-4]==0 for r in tr),
              residual=sum(r[-1] for r in tr),test=len(te),files={k:m.digest(ROOT/k) for k in ("training.csv","scores.csv")})
    m.check(version()==code,"Changed fit")
    m.atomic(ROOT/"fit.json",json.dumps(info,indent=2,allow_nan=False))
    print({k:v for k,v in info.items() if k not in ("code","models","files")},model["size"])


if __name__=="__main__":
    m.lower_priority()
    run()
