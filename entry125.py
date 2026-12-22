"""Forward forecasts of a protective exit given execution. Never use a fill to decide entry."""
import json
import numpy as np
import labels125 as src
from labels125 import a,m,d,u,o,K,ROOT
from performance95 import bootstrap

ATR=u.NAMES.index("atr14")
ARMS=("full","atr")
FIELDS=("full","atr","volatility","median","prior")
CLOCK=u.CALENDAR


def version():
    return dict(src.version(),**{k:m.digest(m.BASE/k) for k in ("entry125.py","reports/entry125/labels.json",
                 "performance95.py","direction98.py")})


def features(x,arm):
    m.check(arm in ARMS and x.shape[-1]==len(u.NAMES),"Wrong schema")
    return np.ascontiguousarray(x if arm=="full" else x[...,ATR:ATR+1]).reshape(-1,len(u.NAMES) if arm=="full" else 1)


def names(arm):
    return list(u.NAMES) if arm=="full" else ["atr14"]


def load(start,arm,sha):
    import lightgbm as lgb
    path=ROOT/start/(arm+".txt")
    m.check(m.digest(path)==sha,"Changed stop model")
    model=lgb.Booster(model_file=str(path))
    m.check(model.feature_name()==names(arm),"Wrong features")
    return model


def forecast(x,y,train,cal,test):
    import lightgbm as lgb
    m.check(y.shape==(cal.stop,K,d.W) and train.stop+1==cal.start and cal.stop+1==test.start and
            len(x)==test.stop,"No embargo")
    cfg=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1,objective="binary")
    rounds=cfg.pop("trees")
    day=a.DAYS[test.start]
    folder=ROOT/day
    folder.mkdir(exist_ok=True,parents=True)
    t,c=y[train].ravel(),y[cal].ravel()
    mask,seen=t>=0,c>=0
    predictions=[]
    models={}
    for arm in ARMS:
        ds=lgb.Dataset(features(x[train],arm)[mask],label=t[mask].astype(np.int32),
                       feature_name=names(arm),categorical_feature=["asset"] if arm=="full" else [])
        path=folder/(arm+".txt")
        lgb.train(cfg,ds,num_boost_round=rounds).save_model(str(path))
        sha=m.digest(path)
        model=load(day,arm,sha)
        raw=model.predict(features(x[cal],arm)[seen],num_threads=4)
        scale=a.calibrate(raw,c[seen])
        models[arm]=dict(hash=sha,scale=vars(scale))
        pred=scale.apply(model.predict(features(x[test],arm),num_threads=4))
        predictions.append(pred.reshape(-1,K,d.W))
    atr=x[test,...,ATR].astype(float)
    median=float(np.median(x[cal,...,ATR].astype(float)))
    pred=np.stack((*predictions,atr,np.full_like(atr,median),np.full_like(atr,c[seen].mean())),axis=-1)
    info=dict(last=a.DAYS[train.stop-1],cal_last=a.DAYS[cal.stop-1],end=a.DAYS[test.stop-1],
              train=int(mask.sum()),stops=int((t>0).sum()),median=median,models=models)
    return pred,info


def allow(out):
    full,atr,value,median,_=np.moveaxis(out,-1,0)
    return dict(original=np.ones_like(full,bool),model=full<=atr,volatility=value<=median)


def quality(out,y):
    mask=y>=0
    count=mask.sum((1,2))
    m.check((count>0).all(),"Day without outcomes")
    stats={}
    err={}
    for name in ("full","atr","prior"):
        p=out[...,FIELDS.index(name)]
        diff=(p-y)**2
        err[name]=np.where(mask,diff,0.).sum((1,2))/count
        stats[name]=dict(brier=float(diff[mask].mean()),predicted=float(p[mask].mean()))
    gains={k:bootstrap((err[k]-err["full"])/len(out),np.zeros(len(out)))["vs_cash"] for k in ("atr","prior")}
    return dict(rows=int(y.size),filled=int(mask.sum()),stops=int((y>0).sum()),rate=float(y[mask].mean()),
                scores=stats,improvement=gains)


def run():
    code=version()
    y=src.read()
    x=np.ascontiguousarray(d.predictors()[:,:K][:,:,:,u.IDS])
    m.check(len(u.NAMES)==107 and not np.isinf(x).any(),"Invalid features")
    scores=np.full((len(CLOCK),K,d.W,len(FIELDS)),np.nan)
    folds={}
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        pred,info=forecast(x[:test.stop],y[:cal.stop],train,cal,test)
        sl=slice(test.start-u.START,test.stop-u.START)
        scores[sl]=pred
        info["quality"]=quality(pred,y[test])
        folds[start]=info
        print(start,info["train"],info["quality"]["improvement"]["atr"],flush=True)
    m.check(code==version() and np.isfinite(scores).all(),"Missing predictions")
    sha=d.train95.save(ROOT/"scores.npz",days=CLOCK,assets=m.ASSETS,fields=FIELDS,out=scores)
    meta=dict(code=code,sha=sha,folds=folds,full=quality(scores,y[u.START:]))
    m.atomic(ROOT/"fit.json",json.dumps(meta,indent=2,allow_nan=False))


def read():
    info=a.ready94.load(ROOT/"fit.json")
    path=ROOT/"scores.npz"
    m.check(info["code"]==version() and info["sha"]==m.digest(path),"Wrong signals")
    with np.load(path,allow_pickle=False) as src:
        m.check(tuple(src["fields"])==FIELDS and tuple(src["days"])==CLOCK and
                tuple(src["assets"])==m.ASSETS,"Bad clock")
        return src["out"],info


if __name__=="__main__":
    m.lower_priority()
    run()
