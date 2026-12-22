"""Factorial input comparison. Keep the 116 clock and all estimator settings fixed."""
import json
import numpy as np
import signals93
import score120 as base
from score120 import t,a,m,d,g,s,u,h,ref,SHORT,RICH

ROOT=m.BASE/"reports/sources121"
SPEC=json.loads((m.BASE/"plan121.json").read_text())
NAMES=tuple(u.NAMES)
CLASSIC=tuple(h.NAMES)
BOOK=tuple(a.BOOK)
TICK=tuple(name for name in NAMES if name.startswith(("count_pressure_","concentration_",
     "largest_buy_","largest_sell_")) or name in signals93.TAIL[:5])
MINUTE=tuple(name for name in NAMES if name not in TICK+BOOK)
SCHEMA={SHORT:CLASSIC,"book56":CLASSIC+BOOK,"minute62":MINUTE,
        "trades83":tuple(n for n in NAMES if n not in BOOK),"depth86":MINUTE+BOOK,RICH:NAMES}
NEW=tuple(k for k in SCHEMA if k not in (SHORT,RICH))


def version():
    return dict(t.version(),**{k:m.digest(m.BASE/k) for k in ("plan121.json","sources121.py",
            "score120.py","reports/length120/result.json","reports/length120/fit.json")})


def ids(arm):
    columns=SCHEMA[arm]
    indices=[d.LOCAL.index(name) for name in columns]
    m.check(len(set(indices))==len(indices) and indices==sorted(indices),"Changed variable order")
    return indices


def fit(x,y,arm,train,cal,test,folder):
    import lightgbm as lgb
    m.check(y.shape==(cal.stop,t.K,d.W) and train.stop+1==cal.start and cal.stop+1==test.start,
            "Future labels")
    names=list(SCHEMA[arm])
    idx=ids(arm)
    def features(period):
        return np.ascontiguousarray(x[period].reshape(-1,len(d.LOCAL))[:,idx])
    params=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1,objective="binary")
    rounds=params.pop("trees")
    ds=lgb.Dataset(features(train),label=y[train].ravel().astype(np.int32),feature_name=names,
                   categorical_feature=["asset"])
    model=lgb.train(params,ds,num_boost_round=rounds)
    path=folder/(arm+".txt")
    model.save_model(str(path))
    model=lgb.Booster(model_file=str(path))
    m.check(model.feature_name()==names,"Wrong model columns")
    def predict(period):
        return model.predict(features(period),num_threads=params["num_threads"]).reshape(-1,t.K,d.W)
    full,parts=g.calibrations(predict(cal),y[cal])
    raw=predict(test)
    p=full.apply(raw)
    robust=p.copy()
    for part in parts:
        robust=np.minimum(robust,part.apply(raw))
    result=np.stack((raw,p,robust),axis=-1)
    meta=dict(hash=m.digest(path),scale=vars(full),sensitivity=[vars(v) for v in parts],
              cutoff=g.needed(full),rows=y[train].size)
    return result,meta


def run():
    code=version()
    m.check(tuple(map(len,SCHEMA.values()))==(32,56,62,83,86,107) and
            len(TICK)==21 and len(BOOK)==24,"Feature partition")
    ROOT.mkdir(exist_ok=True,parents=True)
    _,_,truth,_,_=base.read()
    label=truth[...,0]>u.BARRIER
    x=d.predictors()[:,:t.K].copy()
    output={k:np.full((len(t.CALENDAR),t.K,d.W,len(t.FIELDS)),np.nan) for k in NEW}
    info={}
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        folder=ROOT/start
        folder.mkdir(exist_ok=True)
        end=test.stop
        part=slice(test.start-u.START,end-u.START)
        entry=dict(fit_last=a.DAYS[train.stop-1],calibration_first=a.DAYS[cal.start],
                   calibration_last=a.DAYS[cal.stop-1],end=a.DAYS[test.stop-1])
        for arm in NEW:
            output[arm][part],entry[arm]=fit(x[:end],label[:cal.stop],arm,train,cal,test,folder)
            print(start,arm,flush=True)
        info[start]=entry
    m.check(version()==code and all(np.isfinite(v).all() for v in output.values()),"Incomplete fits")
    sha=d.train95.save(ROOT/"scores.npz",days=t.CALENDAR,assets=m.ASSETS,fields=t.FIELDS,**output)
    m.atomic(ROOT/"fit.json",json.dumps(dict(code=code,sha=sha,folds=info,schema=SCHEMA),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
