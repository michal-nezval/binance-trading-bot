"""Learn continuation risk from earlier market events with a common clock."""
import json
import numpy as np
import minute_spot as spot
import recovery131 as model
import score132 as ref
from score132 import m,a,b,DAYS

ROOT=m.BASE/"reports/hazard133"
TRAIN=b.h.archive.dates("2022-01-01","2024-03-31")
FIELDS="fourth15 fourth10 loss5 loss1 bounce pressure turnover remaining".split()
MODELS=("risk","distance")


def version():
    return dict(ref.version(),**{k:m.digest(m.BASE/k) for k in ("plan133.json","hazard133.py","minute_spot.py",
        "recovery131.py","learn106.py","reports/breadth132/result.json","reports/breadth132/audit.json")})


def features(prefix):
    t=len(prefix)
    m.check(20<=t<=1335 and t%5==0 and np.isfinite(prefix[-16:]).all(),"Invalid window")
    p=prefix[-1,:,3]
    losses=[1-p/prefix[-1-k,:,3] for k in (15,10,5,1)]
    active=(prefix[-5:,:,5].sum(0)>0)&(prefix[-20:-15,:,5].sum(0)>0)
    m.check(active.sum()>=4,"Inactive market")
    rank15=np.sort(losses[0][active])[-4]
    rank10=np.sort(losses[1])[-4]
    low=prefix[-5:,:,2].min(0)
    now=prefix[-5:,:,5].sum(0)
    prior=prefix[-15:-5,:,5].sum(0)
    bought=prefix[-5:,:,7].sum(0)
    result=(rank15,rank10,np.median(losses[2]),np.median(losses[3]),np.median(p/low-1),
            np.median((2*bought-now)/(1+now)),np.median(np.log((1+now/5)/(1+prior/10))),min(1335-t,60)/60)
    m.check(np.isfinite(result).all() and .02-1e-12<=rank15<=.03+1e-12,"Not a valid risk clock")
    return result


def opportunity(x):
    bars=x[:1335].reshape(-1,5,8,8)
    px=bars[:,-1,:,3]
    active=bars[:,:,:,5].sum(1)>0
    both=active[3:]&active[:-3]
    def first(level):
        valid=(px[3:]<=px[:-3]*(1-level/100))&both
        js=np.flatnonzero(valid.sum(1)>=4)
        if not len(js):
            return None
        i=js[0]
        k=np.argmin(np.where(valid[i],px[i+3]/px[i],np.inf))
        return 5*(int(i)+4),int(k)
    return first(2),first(3)


def label(t,later):
    m.check(later is None or t<later<=1335,"Target already known")
    return int(later is not None and later-t<=60)


def training(files):
    quarantine=[]
    records=[]
    for month in sorted(set(d[:7] for d in TRAIN)):
        series=[]
        for asset in m.ASSETS:
            f=spot.ROOT/f"{asset}USDT-1m-{month}.zip"
            m.check(m.digest(f)==files[f.name],"USDT source changed")
            series.append(spot.read(asset,month))
        panel=np.stack(series,axis=1).reshape(-1,1440,8,8)
        for day,x in zip([d for d in TRAIN if d[:7]==month],panel):
            if m.stamp(day) in spot.EXCLUDED:
                m.check(np.isnan(x).all(),"Not quarantined")
                quarantine.append(day)
                continue
            m.check(np.isfinite(x).all(),"Missing minutes")
            early,deep=opportunity(x)
            if early and early!=deep:
                t,k=early
                later=deep[0] if deep else None
                records.append((day,t,m.ASSETS[k],*features(x[:t]),later or -1,label(t,later)))
        if month.endswith(("01","07")):
            print(month,len(records),flush=True)
    return records,quarantine


def fit(rows):
    days=[r[0] for r in rows]
    m.check(all(d in TRAIN for d in days) and days==sorted(set(days)) and
            m.stamp(DAYS[0])-m.stamp(TRAIN[-1])==172800000,"Train/test overlap")
    x=np.array([r[3:-2] for r in rows])
    y=np.array([r[-1] for r in rows])
    m.check(0<y.sum()<len(y) and x.shape==(len(rows),len(FIELDS)),"Degenerate training")
    return {k:model.solve(x if k=="risk" else x[:,:1],y,np.ones(len(y)),True)
            for k in MODELS},float(y.mean())


def predict(models,x):
    return [model.predict(models[k],x if k=="risk" else x[:,:1]) for k in MODELS]


def forecasts(files,models):
    verified=a.panel.verified()
    calendar=ref.schedule()
    records=[]
    for month in sorted(set(d[:7] for d in DAYS)):
        days=[d for d in DAYS if d[:7]==month]
        panel=b.h.load_month(month,days,files,verified)
        for day,x in zip(days,panel,strict=True):
            group=calendar.get(day,{})
            early,deep=opportunity(x)
            m.check((early,deep)==(group.get("broad2"),group.get("broad3")),"Different test clocks")
            if early and early!=deep:
                t,k=early
                records.append((day,t,m.ASSETS[k],*features(x[:t])))
    values=predict(models,np.array([r[3:] for r in records]))
    return [(*r,*p) for r,p in zip(records,zip(*values),strict=True)]


def run():
    code=version()
    root=ref.ROOT
    m.check(a.ready94.load(root/"audit.json")["source"]==m.digest(root/"result.json"),"Invalid controls")
    files=a.ready94.load(b.h.archive.ROOT/"signals.json")["archives"]
    train,gaps=training(files)
    models,base=fit(train)
    print("train",len(train),sum(r[-1] for r in train),base,gaps,flush=True)
    test=forecasts(files,models)
    m.check(code==version() and len(test)==116,"Forecast grid mismatch")
    ROOT.mkdir(exist_ok=True,parents=True)
    header="day minute asset "+" ".join(FIELDS)
    m.save_csv(ROOT/"training.csv",header+" later target",train)
    m.save_csv(ROOT/"forecasts.csv",header+" risk distance",test)
    info=dict(code=code,models=models,base=base,train=len(train),quarantined=gaps,test=len(test),
              files={k:m.digest(ROOT/k) for k in ("training.csv","forecasts.csv")})
    m.atomic(ROOT/"fit.json",json.dumps(info,indent=2,allow_nan=False))
    print("test",len(test),[sum(r[i]>base for r in test) for i in (-2,-1)])


if __name__=="__main__":
    m.lower_priority()
    run()
