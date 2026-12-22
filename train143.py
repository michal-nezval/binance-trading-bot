"""Learn exits after one-hour shocks, wholly on pre-evaluation USDT data."""
import csv
import json
import numpy as np
import liquidate134 as l
from liquidate134 import p,m,a,AGES,NAMES

ROOT=m.BASE/"reports/hour143"
LOAD=a.ready94.load
TRAIN=p.h.TRAIN
FILES=p.b.h.archive.ROOT/"signals.json"


def version():
    return dict(l.version(),**{k:m.digest(m.BASE/k) for k in ("train143.py","plan143.json","minute_spot.py",
        "recovery131.py","reports/paths134/fit.json","reports/size135/result.json","reports/size135/audit.json")})


def first(raw,level,minutes=60):
    m.check(minutes in (15,60) and level in (1,2,3),"Unknown shock")
    n=min(len(raw)//5,267)
    lag=minutes//5
    if n<=lag:
        return None
    bars=raw[:5*n].reshape(n,5,8,8)
    end=bars[:,-1,:,3]
    active=bars[:,:,:,5].sum(1)>0
    eligible=(end[lag:]<=end[:-lag]*(1-level/100))&active[lag:]&active[:-lag]
    choices=np.flatnonzero(eligible.sum(1)>=4)
    if not len(choices):
        return None
    j=int(choices[0])
    ratio=end[j+lag]/end[j]
    return (j+lag+1)*5,int(np.argmin(np.where(eligible[j],ratio,np.inf)))


def features(prefix,t,k,minutes=60):
    m.check(minutes in (15,60) and len(prefix)-t in AGES and t>=minutes+5,"Wrong clock")
    close=prefix[:,:,3]
    drop=1-close[t-1,k]/close[t-1-minutes,k]
    m.check(drop>=.01-1e-12,"Not a shock")
    moves=np.stack([(close[-1]/close[-1-lag]-1)/drop for lag in (1,5,15)])
    vol=prefix[-5:,:,5].sum(0)
    buy=prefix[-5:,:,7].sum(0)
    pressure=(2*buy-vol)/(1+vol)
    prior=prefix[-15:-5,k,5].sum()
    low=prefix[-5:,k,2].min()
    values=np.r_[drop,moves[:,k],np.median(moves,axis=1),np.sort(moves[-1])[3],
                 (close[-1,k]/low-1)/drop,pressure[k],np.median(pressure),np.log((1+vol[k]/5)/(1+prior/10))]
    m.check(values.shape==(len(NAMES),) and np.isfinite(values).all(),"Bad feature")
    return values


def examples(raw,t,k):
    book=p.proxy.minutes(raw[:,k])
    states={}
    def track(slot,state):
        age=slot*5-t
        if age in AGES:
            states[age]=state[0,3]
        return p.s.hold(slot,state)
    tx=p.s.q.order(book,t//5,p.o.f.TICKET,"normal",track,False)
    if not tx or not states:
        return
    delay,share,_,sell=p.o.f.rates("normal")
    m.check(tx.trigger<=t+60 and tx.left==0,"Invalid expiry")
    for age in AGES:
        if age not in states:
            m.check(t+age>=tx.trigger,"Missed step")
            break
        f=features(raw[:t+age],t,k)
        exit_fill=book.sell.take(t+age+delay,1440,tx.qty,share)
        net=float(exit_fill.got)*sell-tx.paid
        yield age,*f,float(states[age])/f[0],tx.paid,net,tx.net


def generate():
    hashes=LOAD(FILES)["archives"]
    for month in sorted(set(d[:7] for d in TRAIN)):
        series=[]
        for asset in m.ASSETS:
            path=p.h.spot.ROOT/f"{asset}USDT-1m-{month}.zip"
            m.check(m.digest(path)==hashes[path.name],"Changed training data")
            series.append(p.h.spot.read(asset,month))
        panel=np.stack(series,axis=1).reshape(-1,1440,8,8)
        days=[d for d in TRAIN if d[:7]==month]
        for day,raw in zip(days,panel):
            if m.stamp(day) in p.h.spot.EXCLUDED:
                m.check(np.isnan(raw).all(),"Expected gap")
                continue
            picks=sorted({v for level in (1,2,3) if (v:=first(raw,level))})
            for t,k in picks:
                for sample in examples(raw,t,k):
                    yield day,t,m.ASSETS[k],1/len(picks),*sample
        if month.endswith(("01","07")):
            print("train",month,flush=True)


def run():
    code=version()
    m.check(TRAIN[0]=="2022-01-01" and TRAIN[-1]=="2024-03-30" and min(p.TEST)=="2024-04-01","Date separation")
    ROOT.mkdir(exist_ok=True,parents=True)
    records=list(generate())
    path=ROOT/"training.csv"
    m.save_csv(path,"day minute asset weight age "+" ".join(NAMES)+" held paid now expiry",records)
    with path.open(newline="") as src:
        models,ledger=l.fit(list(csv.DictReader(src)))
    m.save_csv(ROOT/"targets.csv","day minute asset age block delta",ledger)
    m.check(len(ledger)==len(records) and code==version(),"Bad training")
    info=dict(code=code,models=models,train=len(records),cases=sum(row[4]==5 for row in records),
              days=len(set(row[0] for row in records)),files={k:m.digest(ROOT/k) for k in ("training.csv","targets.csv")})
    m.atomic(ROOT/"fit.json",json.dumps(info,indent=2,allow_nan=False))
    print(info["train"],info["cases"],info["days"])


if __name__=="__main__":
    m.lower_priority()
    run()
