"""Separate future price and simulated entry capacity using strictly historical training weights."""
import json
import numpy as np
import liquidity93
import shadow115
import check115
from shadow115 import a,w,d,m,o,K,EARLY,DAYS,START

ROOT=m.BASE/"reports/separate116"
SPEC=json.loads((m.BASE/"plan116.json").read_text())
CALENDAR=EARLY+DAYS
FIELDS=("gross","weighted","fraction","prob","base_fraction","base_prob")
IDS=w.columns("intraday")
NAMES=[d.LOCAL[i] for i in IDS]
BUY,SELL=o.f.rates("normal")[2:]
BARRIER=BUY/SELL-1


def version():
    return dict(w.version(),**{k:m.digest(m.BASE/k) for k in ("plan115.json","shadow115.py",
        "plan116.json","separate116.py","check115.py","liquidity93.py","signals93.py","panel93.py")})


def targets():
    verified=a.panel.verified()
    y=np.full((len(a.DAYS),K,d.W,3),np.nan)
    for month in sorted({day[:7] for day in a.DAYS}):
        days=[day for day in m.DAYS if day[:7]==month]
        skip=int(days[0]==m.DAYS[0])
        first=a.DAYS.index(days[skip])
        part=slice(first,first+len(days)-skip)
        for k,asset in enumerate(m.ASSETS):
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==verified[path.name],"Changed minutes")
            with np.load(path,allow_pickle=False) as z:
                m.check(z["days"].tolist()==days and tuple(z["columns"])==m.COLUMNS and
                        z["asset"].item()==asset,"Misaligned endpoint")
                x=z["values"][skip:]
                gross,printed=check115.returns(x)
                paid=liquidity93.capacity(x[:,:,m.COLUMNS.index("buy_quote")],"normal")[:,:K]
                y[part,:,k,0]=gross/10000.
                y[part,:,k,1]=paid/o.f.TICKET
                y[part,:,k,2]=printed
    m.check(np.isfinite(y).all() and (y[...,1]>=0).all() and (y[...,1]<=1).all(),"Bad outcomes")
    return y


def folds():
    i=START
    for train,cal,test in (*shadow115.folds(),*w.folds()):
        m.check(train.stop+1==cal.start and cal.stop+1==test.start==i,"Invalid embargo")
        i=test.stop
        yield train,cal,test
    m.check(i==len(a.DAYS) and a.DAYS[START:]==CALENDAR,"Missing days")


def weights(fraction):
    m.check((fraction>=0).all() and (fraction<=1).all() and fraction.mean()>0,"Bad training mass")
    return fraction/fraction.mean()


def estimate(x,y,train,cal,test,folder):
    import lightgbm as lgb
    m.check(y.shape==(cal.stop,K,d.W,3) and train.stop<cal.start and cal.stop<test.start,
            "Future labels")
    params=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1)
    rounds=params.pop("trees")
    def design(period):
        return np.ascontiguousarray(x[period].reshape(-1,len(d.LOCAL))[:,IDS])
    u,v,z=map(design,(train,cal,test))
    def scale(data):
        return np.maximum(data[:,NAMES.index("atr14")].astype(float),a.SPEC["risk_floor"])
    price,frac=y[train,...,0].ravel(),y[train,...,1].ravel()
    meta={}
    def fit(key,target,weight=None):
        binary=key=="prob"
        data=lgb.Dataset(u,label=target,weight=weight,feature_name=NAMES,categorical_feature=["asset"])
        model=lgb.train(dict(params,objective="binary" if binary else "regression"),data,num_boost_round=rounds)
        path=folder/(key+".txt")
        model.save_model(str(path))
        model=lgb.Booster(model_file=str(path))
        m.check(model.feature_name()==NAMES,"Model schema")
        meta[key]=dict(hash=m.digest(path),rows=len(target))
        def predict(data):
            return model.predict(data,num_threads=params["num_threads"])
        pred=predict(z)
        if binary:
            adjust=a.calibrate(predict(v),y[cal,...,0].ravel()>BARRIER)
            pred=adjust.apply(pred)
            meta[key]["calibration"]=vars(adjust)
        return pred.reshape(test.stop-test.start,K,d.W)
    label=price/scale(u)
    unit=scale(z).reshape(test.stop-test.start,K,d.W)
    gross=fit("gross",label)*unit
    weighted=fit("weighted",label,weights(frac))*unit
    fill=np.clip(fit("fraction",frac),0.,1.)
    prob=fit("prob",(price>BARRIER).astype(np.int32))
    def reference(data):
        return np.broadcast_to(data.mean((0,1)),fill.shape)
    out=np.stack((gross,weighted,fill,prob,reference(y[cal,...,1]),
                 reference(y[cal,...,0]>BARRIER)),axis=-1)
    return out,meta


def run():
    ready=a.verified()
    code=version()
    ROOT.mkdir(exist_ok=True,parents=True)
    y=targets()
    x=d.predictors()[:,:K].copy()
    out=np.full((len(CALENDAR),K,d.W,len(FIELDS)),np.nan)
    meta={}
    for train,cal,test in folds():
        day=a.DAYS[test.start]
        folder=ROOT/day
        folder.mkdir(exist_ok=True)
        dst=slice(test.start-START,test.stop-START)
        out[dst],info=estimate(x,y[:cal.stop],train,cal,test,folder)
        meta[day]=dict(models=info,training_end=a.DAYS[train.stop-1],calibration_start=a.DAYS[cal.start],
                       calibration_end=a.DAYS[cal.stop-1],end=a.DAYS[test.stop-1])
        print(day,flush=True)
    m.check(np.isfinite(out).all() and version()==code and a.verified()==ready,"Model drift")
    axes=dict(days=CALENDAR,assets=m.ASSETS)
    sig=d.train95.save(ROOT/"forecasts.npz",fields=FIELDS,out=out,**axes)
    labels=d.train95.save(ROOT/"outcomes.npz",y=y[START:],**axes)
    m.atomic(ROOT/"fit.json",json.dumps(dict(ready=ready,code=code,folds=meta,signals=sig,
                                           labels=labels),indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
