"""Two-stage forecasts of the size and direction of a four-hour net trade."""
import json
import numpy as np
from labels113 import a,d,m,o,ROOT,SPEC,K,LIMIT

ARMS=(SPEC["primary"],SPEC["control"])
FIELDS=("size","direction","base_size","base_direction","expected")


def labels():
    info=a.ready94.load(ROOT/"labels.json")
    path=ROOT/"net.npz"
    m.check(info==dict(ready=a.verified(),net=m.digest(path),script=m.digest(m.BASE/"labels113.py"),
                       plan=m.digest(m.BASE/"plan113.json")),"Changed outcome evidence")
    with np.load(path,allow_pickle=False) as z:
        y=z["net"]
        m.check(tuple(z["days"])==a.DAYS and tuple(z["assets"])==m.ASSETS and
                y.shape==(len(a.DAYS),K,d.W) and np.isfinite(y).all(),"Misaligned outcome axes")
    return y


def folds():
    for past,test in d.folds():
        cal=slice(past.stop-SPEC["calibration_days"],past.stop)
        train=slice(0,cal.start-1)
        m.check(60<=train.stop<cal.start<cal.stop<test.start,"Bad temporal boundaries")
        yield train,cal,test


def columns(arm):
    m.check(arm in ARMS,"Bad arm")
    return [i for i,k in enumerate(d.LOCAL) if arm==ARMS[0] or k not in a.panel.s.TREND]


def groups(y):
    return y<=-LIMIT,np.abs(y)<LIMIT,y>=LIMIT


def expected(size,direction,means):
    neg,center,pos=means
    return (1-size)*center+size*((1-direction)*neg+direction*pos)


def forecast(x,train,cal,test,y,arm,folder):
    import lightgbm as lgb
    ids=columns(arm)
    names=[d.LOCAL[i] for i in ids]
    def features(period):
        return np.ascontiguousarray(x[period].reshape(-1,len(d.LOCAL))[:,ids])
    u,v,w=map(features,(train,cal,test))
    m.check(y.shape==(cal.stop,K,d.W) and len(w)==(test.stop-test.start)*K*d.W,"Invalid horizon")
    params=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1,objective="binary")
    trees=params.pop("trees")
    meta={}
    def fit(name,mask,truth,eligible,observed):
        data=lgb.Dataset(u[mask],label=truth[mask].astype(np.int32),feature_name=names,
                         categorical_feature=["asset"])
        model=lgb.train(params,data,num_boost_round=trees)
        path=folder/f"{arm}-{name}.txt"
        model.save_model(str(path))
        model=lgb.Booster(model_file=str(path))
        m.check(model.feature_name()==names,"Wrong model schema")
        def predict(z):
            return model.predict(z,num_threads=params["num_threads"])
        adjust=a.calibrate(predict(v[eligible]),observed[eligible])
        meta[name]=dict(model=m.digest(path),train=int(mask.sum()),calibration=vars(adjust))
        return adjust.apply(predict(w)),adjust.prior
    t,c=y[train].ravel(),y[cal].ravel()
    large,seen=np.abs(t)>=LIMIT,np.abs(c)>=LIMIT
    p,b=fit("size",np.ones_like(large),large,np.ones_like(seen),seen)
    r,h=fit("direction",large,t>0,seen,c>0)
    means=[float(c[g].mean()) for g in groups(c)]
    m.check(np.isfinite(means).all(),"Empty calibration group")
    meta["means"]=means
    z=np.stack([p,r,np.full_like(p,b),np.full_like(r,h),expected(p,r,means)],axis=-1)
    return z.reshape(-1,K,d.W,len(FIELDS)),meta


def version():
    return dict(d.version(),**{k:m.digest(m.BASE/k) for k in
            ("plan113.json","labels113.py","waves113.py","reports/waves113/labels.json")})


def run():
    code=version()
    y=labels()
    x=d.predictors()[:,:K].copy()
    signals={k:np.full((len(d.tape.TEST),K,d.W,len(FIELDS)),np.nan) for k in ARMS}
    meta={}
    for train,cal,test in folds():
        day=a.DAYS[test.start]
        folder=ROOT/day
        folder.mkdir(exist_ok=True)
        info=dict(fit_last=a.DAYS[train.stop-1],cal_first=a.DAYS[cal.start],
                  cal_last=a.DAYS[cal.stop-1],end=a.DAYS[test.stop-1])
        for arm in ARMS:
            dest=slice(test.start-d.START,test.stop-d.START)
            signals[arm][dest],info[arm]=forecast(x,train,cal,test,y[:cal.stop],arm,folder)
            print(day,arm,flush=True)
        meta[day]=info
    m.check(version()==code and all(np.isfinite(v).all() for v in signals.values()),"Incomplete fit")
    sha=d.train95.save(ROOT/"signals.npz",days=d.tape.TEST,assets=m.ASSETS,fields=FIELDS,**signals)
    m.atomic(ROOT/"fit.json",json.dumps(dict(code=code,signals=sha,folds=meta),indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
