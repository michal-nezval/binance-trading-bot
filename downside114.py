"""Direct loss frequency and conditional size on the chronological folds of 113."""
import json
import numpy as np
import score113 as s
from score113 import w,a,d,m,o,K,LIMIT,DAYS

ROOT=m.BASE/"reports/downside114"
SPEC=json.loads((m.BASE/"plan114.json").read_text())
FIELDS=("probability","magnitude")
CONTROL="intraday"


def severity(raw,observed):
    x,y=map(lambda v:np.asarray(v,dtype=float),(raw,observed))
    m.check(x.shape==y.shape and x.ndim==1 and len(x)>1 and np.isfinite([x,y]).all()
            and (y>=LIMIT).all(),"Bad loss calibration")
    dx=x-x.mean()
    slope=max(0.,float(dx@(y-y.mean())/(dx@dx))) if dx@dx>1e-12 else 0.
    return dict(intercept=float(y.mean()-slope*x.mean()),slope=slope,support=len(x))


def magnitude(x,fit):
    return np.maximum(LIMIT,fit["intercept"]+fit["slope"]*x)


def version():
    return dict(w.version(),**{k:m.digest(m.BASE/k) for k in ("plan114.json","downside114.py",
            "score113.py","reports/waves113/fit.json","reports/waves113/result.json")})


def forecast(x,y,train,cal,test,folder):
    import lightgbm as lgb
    m.check(y.shape==(cal.stop,K,d.W) and train.stop+1==cal.start and cal.stop+1==test.start,
            "Incorrect calibration embargo")
    idx=w.columns(CONTROL)
    names=[d.LOCAL[i] for i in idx]
    def features(period):
        return np.ascontiguousarray(x[period].reshape(-1,len(d.LOCAL))[:,idx])
    u,v,z=map(features,(train,cal,test))
    t,c=y[train].ravel(),y[cal].ravel()
    bad,seen=t<=-LIMIT,c<=-LIMIT
    params=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1)
    trees=params.pop("trees")
    details={}
    def fit(name,objective,inputs,target,held):
        ds=lgb.Dataset(inputs,label=target,feature_name=names,categorical_feature=["asset"])
        model=lgb.train(dict(params,objective=objective),ds,num_boost_round=trees)
        path=folder/(name+".txt")
        model.save_model(str(path))
        details[name]=dict(hash=m.digest(path),train=len(target))
        model=lgb.Booster(model_file=str(path))
        m.check(model.feature_name()==names,"Wrong columns")
        return tuple(model.predict(data,num_threads=params["num_threads"]) for data in (held,z))
    p,q=fit("loss","binary",u,bad.astype(np.int32),v)
    corr=a.calibrate(p,seen)
    details["loss"]["calibration"]=vars(corr)
    h,r=fit("amount","regression",u[bad],-t[bad],v[seen])
    scale=severity(h,-c[seen])
    details["amount"]["calibration"]=scale
    result=np.stack((corr.apply(q),magnitude(r,scale)),axis=-1)
    return result.reshape(-1,K,d.W,2),details


def run():
    code=version()
    y=w.labels()
    s.signals()
    x=d.predictors()[:,:K].copy()
    out=np.full((len(DAYS),K,d.W,2),np.nan)
    meta={}
    for train,cal,test in w.folds():
        day=a.DAYS[test.start]
        folder=ROOT/day
        folder.mkdir(exist_ok=True,parents=True)
        dst=slice(test.start-d.START,test.stop-d.START)
        out[dst],info=forecast(x,y[:cal.stop],train,cal,test,folder)
        meta[day]=dict(info,trained_through=a.DAYS[train.stop-1],calibration_start=a.DAYS[cal.start],
                       calibration_end=a.DAYS[cal.stop-1],end=a.DAYS[test.stop-1])
        print(day,flush=True)
    m.check(np.isfinite(out).all() and version()==code,"Incomplete or mixed model")
    sha=d.train95.save(ROOT/"risk.npz",days=DAYS,assets=m.ASSETS,fields=FIELDS,risk=out)
    m.atomic(ROOT/"fit.json",json.dumps(dict(code=code,folds=meta,signals=sha),indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
