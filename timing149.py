"""Learn the incremental return of entry before the first minute closes."""
from collections import Counter
import json
import numpy as np
import paths134 as p
from paths134 import m,a,h,b
import recovery131 as model

ROOT=m.BASE/"reports/timing149"
NAMES=model.NAMES+["market1","pressure1","volume1"]
CAP=500
_,SHARE,BUY,SELL=p.o.f.rates("normal")
LEVELS=("broad3","broad2")


def version():
    return dict(p.version(),**{k:m.digest(m.BASE/k) for k in (
        "timing149.py","plan149.json","paths134.py","reports/paths134/input.json")})


def features(prefix,k):
    m.check(len(prefix)>=20 and len(prefix)%5==0,"Invalid decision time")
    drop,shape=model.features(prefix,k)
    last=prefix[-1]
    market=np.median(last[:,3]/prefix[-2,:,3]-1)/drop
    pressure=(2*last[k,7]-last[k,5])/(1+last[k,5])
    share=last[k,5]/(1+prefix[-5:,k,5].sum())
    inputs=np.r_[shape,market,pressure,share]
    m.check(len(inputs)==len(NAMES) and np.isfinite(inputs).all(),"Invalid inputs")
    return drop,inputs


def outcome(book,t,offset):
    m.check(offset in (0,1),"Unknown timing")
    start=t+offset
    share=SHARE*(.75 if offset==0 else 1.)
    src=book.buy.take(start,start+1,CAP/BUY,share)
    if src.used==0:
        return 0.
    price=float(src.used/src.got)
    triggered=np.flatnonzero(book.close[start:t+10]<=price*.97)
    sale=start+int(triggered[0])+2 if len(triggered) else t+11
    dst=book.sell.take(sale,1440,float(src.got),SHARE)
    m.check(dst.used>=src.got*(1-1e-10),"Training residual")
    return float(dst.got*SELL-src.used*BUY)


def training(files):
    for month in sorted(set(day[:7] for day in h.TRAIN)):
        chunks=[]
        for asset in m.ASSETS:
            f=h.spot.ROOT/f"{asset}USDT-1m-{month}.zip"
            m.check(m.digest(f)==files[f.name],"Changed USDT candles")
            chunks.append(h.spot.read(asset,month))
        panel=np.stack(chunks,axis=1).reshape(-1,1440,8,8)
        for day,x in zip([d for d in h.TRAIN if d[:7]==month],panel):
            if m.stamp(day) in h.spot.EXCLUDED:
                m.check(np.isnan(x).all(),"Quarantine failed")
                continue
            m.check(np.isfinite(x).all(),"Incomplete day")
            books={}
            for t,k in model.events(x,.005):
                if k not in books:
                    books[k]=p.proxy.minutes(x[:,k])
                drop,z=features(x[:t],k)
                early,wait=(outcome(books[k],t,j) for j in (0,1))
                yield day,t,m.ASSETS[k],drop,*z,early,wait
        if month.endswith(("01","07")):
            print("train",month,flush=True)


def fit(rows):
    counts=Counter(r[0] for r in rows)
    m.check(counts and set(counts)<=set(h.TRAIN) and h.TRAIN[-1]<p.TEST[0],"Nontraining day")
    x=np.array([r[4:-2] for r in rows])
    y=np.array([(r[-2]-r[-1])/(CAP*r[3]) for r in rows])
    w=np.array([1/counts[r[0]] for r in rows])
    m.check(x.shape==(len(rows),len(NAMES)),"Missing feature")
    return dict(delta=model.solve(x,y,w),prob=model.solve(x,y>0,w,True),
                base=float(np.average(y>0,weights=w)),days=len(counts),count=len(rows),
                first=min(counts),last=max(counts))


def forecast(fit,x):
    return tuple(float(model.predict(fit[key],x[None,:])[0]) for key in ("delta","prob"))


def forecasts(files,params):
    schedule=p.schedule()
    verified=a.panel.verified()
    for month in sorted(set(d[:7] for d in p.TEST)):
        days=[d for d in p.TEST if d[:7]==month]
        panel=b.h.load_month(month,days,files,verified)
        for day,x in zip(days,panel,strict=True):
            picks=b.pick(x)
            for level in LEVELS:
                expected=schedule.get(day,{}).get(level)
                m.check((expected is None)==(level not in picks),"Lost event")
                if expected is None:
                    continue
                t,k=expected
                m.check(picks[level][:2]==(t,m.ASSETS[k]),"Changed proposal")
                drop,z=features(x[:t],k)
                yield level,day,t,m.ASSETS[k],drop,*z,*forecast(params,z)
        if month.endswith(("01","07")):
            print("test",month,flush=True)


def run():
    code=version()
    files=a.ready94.load(b.h.archive.ROOT/"signals.json")["archives"]
    ROOT.mkdir(exist_ok=True,parents=True)
    rows=list(training(files))
    params=fit(rows)
    print("fit",params["count"],params["days"],params["base"],flush=True)
    cols="day minute asset drop "+" ".join(NAMES)
    m.save_csv(ROOT/"training.csv",cols+" early wait",rows)
    m.atomic(ROOT/"fit.json",json.dumps(params,indent=2,allow_nan=False))
    estimates=list(forecasts(files,params))
    m.check(Counter(r[0] for r in estimates)==dict(broad3=55,broad2=144) and code==version(),"Missing data")
    m.save_csv(ROOT/"predictions.csv","level "+cols+" delta prob",estimates)
    files={k:m.digest(ROOT/k) for k in ("fit.json","training.csv","predictions.csv")}
    m.atomic(ROOT/"inputs.json",json.dumps(dict(code=code,files=files),indent=2))
    print("scored",len(estimates))


if __name__=="__main__":
    m.lower_priority()
    run()
