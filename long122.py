"""Expand the 62 minute predictors into the older USDC archive. Identical short-model settings."""
import json
import numpy as np
import minute121 as ex
import score121 as q
from score121 import a,f,t,m,d,g,u,s
from score120 import h

ROOT=m.BASE/"reports/long122"
SPEC=json.loads((m.BASE/"plan122.json").read_text())
DAYS=t.DAYS
START=DAYS.index(SPEC["extra_folds"][0])
HISTORY=DAYS[START:]
BOUNDARY=t.OFFSET-START
LONG="long62"


def version():
    return dict(f.version(),**{k:m.digest(m.BASE/k) for k in ("plan122.json","long122.py","minute121.py",
        "score121.py","reports/sources121/minutes.json","reports/sources121/fit.json",
        "reports/sources121/result.json","reports/sources121/audit.json")})


def read():
    info=a.ready94.load(ex.ROOT/"minutes.json")
    path=ex.CACHE/"extra.npz"
    m.check(info["code"]==f.version() and info["script"]==m.digest(m.BASE/"minute121.py")
            and info["sha"]==m.digest(path),"Wrong minute extension")
    x,y=h.read()
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==DAYS and tuple(z["assets"])==m.ASSETS
                and h.NAMES+tuple(z["fields"])==f.SCHEMA[q.M],"Incompatible candles")
        panel=np.concatenate((x,z["values"]),axis=-1)
    del x
    m.check(np.isfinite(panel).all() and panel.shape==(len(DAYS),t.K,d.W,62),"Incomplete panel")
    return panel,y


def folds():
    borders=[DAYS.index(k) for k in SPEC["extra_folds"]]+[t.OFFSET]
    for i,j in zip(borders[:-1],borders[1:],strict=True):
        m.check(60<=i-62 and i<j,"Insufficient history")
        yield slice(0,i-62),slice(i-61,i-1),slice(i,j)
    for arm,train,cal,test in t.folds():
        if arm==t.LONG:
            yield train,cal,test


def fit(x,y,train,cal,test,path):
    import lightgbm as lgb
    names=list(f.SCHEMA[q.M])
    m.check(train.start==0 and train.stop+1==cal.start and cal.stop+1==test.start and
            y.shape==(cal.stop,t.K,d.W) and x.shape==(test.stop,t.K,d.W,len(names)),"Label cutoff")
    cfg=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1,objective="binary")
    rounds=cfg.pop("trees")
    def features(period):
        return x[period].reshape(-1,len(names))
    data=lgb.Dataset(features(train),label=y[train].ravel().astype(np.int32),feature_name=names,
                     categorical_feature=["asset"])
    model=lgb.train(cfg,data,num_boost_round=rounds)
    model.save_model(str(path))
    model=lgb.Booster(model_file=str(path))
    m.check(model.feature_name()==names,"Wrong features")
    def predict(period):
        return model.predict(features(period),num_threads=cfg["num_threads"]).reshape(-1,t.K,d.W)
    full,parts=g.calibrations(predict(cal),y[cal])
    raw=predict(test)
    p=full.apply(raw)
    consensus=np.minimum.reduce([p]+[v.apply(raw) for v in parts])
    result=np.stack((raw,p,consensus),axis=-1)
    info=dict(first=DAYS[0],last=DAYS[train.stop-1],rows=y[train].size,
              cal_first=DAYS[cal.start],cal_last=DAYS[cal.stop-1],end=DAYS[test.stop-1],
              hash=m.digest(path),scale=vars(full),sensitivity=[vars(v) for v in parts],
              cutoff=g.needed(full),coverage={k:g.support(result[...,i]) for i,k in enumerate(t.FIELDS)})
    return result,info


def run():
    code=version()
    ROOT.mkdir(exist_ok=True,parents=True)
    x,y=read()
    label=y[...,0]>u.BARRIER
    scores=np.full((len(HISTORY),t.K,d.W,len(t.FIELDS)),np.nan)
    info={}
    for train,cal,test in folds():
        date=DAYS[test.start]
        sl=slice(test.start-START,test.stop-START)
        m.check(np.isnan(scores[sl]).all(),"Duplicate predictions")
        scores[sl],meta=fit(x[:test.stop],label[:cal.stop],train,cal,test,ROOT/(date+".txt"))
        info[date]=meta
        print(date,meta["rows"],meta["coverage"]["calibrated"]["days"],
              meta["coverage"]["consensus"]["days"],flush=True)
    m.check(version()==code and np.isfinite(scores).all(),"Mixed or incomplete forecasts")
    sha=d.train95.save(ROOT/"scores.npz",days=HISTORY,assets=m.ASSETS,fields=t.FIELDS,scores=scores)
    m.atomic(ROOT/"fit.json",json.dumps(dict(code=code,sha=sha,folds=info),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
