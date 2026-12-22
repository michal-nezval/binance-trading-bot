"""Train only on historical records available at the same clock, varying the start of training."""
import json
import numpy as np
import history119 as h
import mapping119 as g
import score119 as ref
from mapping119 import m,a,d,s,u,K,CALENDAR

ROOT=m.BASE/"reports/length120"
SPEC=json.loads((m.BASE/"plan120.json").read_text())
DAYS=h.DAYS[1:]
OFFSET=DAYS.index(a.DAYS[0])
LONG="long32"
SHORT="short32"
RICH="short107"
FIELDS=("raw","calibrated","consensus")
WINDOWS={"additional":slice(0,u.START),**{k:slice(u.START+sl.start,u.START+sl.stop)
         for k,sl in s.PERIODS.items()}}


def version():
    return dict(h.version(),**{k:m.digest(m.BASE/k) for k in ("plan120.json","length120.py",
            "score119.py","reports/mapping119/history.json","reports/mapping119/result.json")})


def folds():
    m.check(DAYS[OFFSET:]==a.DAYS and a.DAYS[u.START:]==CALENDAR,"Misaligned days")
    first=OFFSET
    def split(arm,start,end):
        cal=slice(start-61,start-1)
        fit=slice(0 if arm==LONG else OFFSET,cal.start-1)
        m.check(fit.stop-fit.start>=60 and fit.stop<cal.start<cal.stop<start<end<=len(DAYS),
                "Not enough history")
        return arm,fit,cal,slice(start,end)
    yield split(LONG,first,first+u.START)
    for train,cal,test in u.folds():
        for arm in (LONG,SHORT):
            row=split(arm,OFFSET+test.start,OFFSET+test.stop)
            m.check(DAYS[row[2]]==a.DAYS[cal] and DAYS[row[3]]==a.DAYS[test]
                    and (arm==LONG or DAYS[row[1]]==a.DAYS[train]),"Wrong historical dates")
            yield row


def fit(x,labels,train,cal,test,path):
    import lightgbm as lgb
    m.check(x.shape==(test.stop,K,d.W,len(h.NAMES)) and labels.shape==(cal.stop,K,d.W)
            and train.stop+1==cal.start and cal.stop+1==test.start,"Label leakage")
    params=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1,objective="binary")
    rounds=params.pop("trees")
    def features(period):
        return x[period].reshape(-1,len(h.NAMES))
    ds=lgb.Dataset(features(train),label=labels[train].ravel().astype(np.int32),
                   feature_name=list(h.NAMES),categorical_feature=["asset"])
    model=lgb.train(params,ds,num_boost_round=rounds)
    model.save_model(str(path))
    model=lgb.Booster(model_file=str(path))
    m.check(model.feature_name()==list(h.NAMES),"Bad model columns")
    def predict(period):
        return model.predict(features(period),num_threads=params["num_threads"]).reshape(-1,K,d.W)
    full,parts=g.calibrations(predict(cal),labels[cal])
    raw=predict(test)
    p=full.apply(raw)
    consensus=p.copy()
    for part in parts:
        consensus=np.minimum(consensus,part.apply(raw))
    result=np.stack((raw,p,consensus),axis=-1)
    meta=dict(first=DAYS[train.start],last=DAYS[train.stop-1],rows=labels[train].size,
              cal_first=DAYS[cal.start],cal_last=DAYS[cal.stop-1],end=DAYS[test.stop-1],
              hash=m.digest(path),scale=vars(full),sensitivity=[vars(v) for v in parts],
              cutoff=g.needed(full),coverage={k:g.support(result[...,i]) for i,k in enumerate(FIELDS)})
    return result,meta


def run():
    code=version()
    x,y=h.read()
    m.check(x.shape==(len(DAYS),K,d.W,len(h.NAMES)) and len(h.NAMES)==32,"Unexpected training data")
    labels=y[...,0]>u.BARRIER
    ROOT.mkdir(exist_ok=True,parents=True)
    results={}
    info={}
    for arm,train,cal,test in folds():
        key=arm+"-"+DAYS[test.start]
        folder=ROOT/key
        folder.mkdir(exist_ok=True)
        forecast,meta=fit(x[:test.stop],labels[:cal.stop],train,cal,test,folder/"model.txt")
        results.setdefault(arm,[]).append(forecast)
        info[key]=meta
        print(key,meta["rows"],meta["coverage"]["calibrated"]["days"],
              meta["coverage"]["consensus"]["days"],flush=True)
    arrays={k:np.concatenate(v) for k,v in results.items()}
    for key,days in ((LONG,a.DAYS),(SHORT,CALENDAR)):
        m.check(arrays[key].shape==(len(days),K,d.W,3) and np.isfinite(arrays[key]).all(),
                "Incomplete forecast panel")
    m.check(version()==code,"Input change")
    digest=d.train95.save(ROOT/"scores.npz",days=a.DAYS,common=CALENDAR,assets=m.ASSETS,fields=FIELDS,**arrays)
    m.atomic(ROOT/"fit.json",json.dumps(dict(code=code,sha=digest,folds=info),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
