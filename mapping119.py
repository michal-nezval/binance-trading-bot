"""Identify the source of strong 116 forecasts without changing or refitting the tree model."""
import json
import numpy as np
import cross118 as c
from cross118 import m,d,a,s,K,CALENDAR

u=s.u
ROOT=m.BASE/"reports/mapping119"
SPEC=json.loads((m.BASE/"plan119.json").read_text())
ARMS=("raw","calibrated","consensus")


def version():
    return dict(c.version(),**{k:m.digest(m.BASE/k) for k in ("plan119.json","mapping119.py",
        "reports/cross118/result.json","reports/cross118/audit.json")})


def blocks(n):
    m.check(n==60,"Unexpected calibration length")
    for start in range(0,n,10):
        keep=np.ones(n,dtype=bool)
        keep[start:start+10]=False
        yield keep


def needed(scale):
    if scale.slope==0.:
        return 0. if scale.prior>=.60 else None
    return float(a.sigmoid((a.logit(.60)-scale.intercept)/scale.slope))


def breadth(p):
    return (p>=.60).sum(-1)>=4


def support(p):
    ok=breadth(p)
    return dict(maximum=float(p.max()),fourth_max=float(np.partition(p,-4,axis=2)[:,:,-4].max()),
                observations=int((p>=.60).sum()),clocks=int(ok.sum()),days=int(ok.any(1).sum()))


def calibrations(before,known):
    m.check(before.shape==known.shape and len(before)==60,"Wrong calibration rows")
    full=a.calibrate(before.ravel(),known.ravel())
    parts=[a.calibrate(before[keep].ravel(),known[keep].ravel()) for keep in blocks(len(before))]
    return full,parts


def run():
    import lightgbm as lgb
    ROOT.mkdir(exist_ok=True,parents=True)
    code=version()
    info=a.ready94.load(u.ROOT/"fit.json")
    x,y=s.read()
    label=u.targets()[...,0]>u.BARRIER
    m.check(np.array_equal(label[u.START:],y[...,0]>u.BARRIER),"Different price targets")
    fields=d.predictors()[:,:K]
    raw=np.full_like(x[...,3],np.nan)
    robust=np.full_like(raw,np.nan)
    meta={}
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        fold=info["folds"][start]
        ref=fold["models"]["prob"]
        path=u.ROOT/start/"prob.txt"
        m.check(m.digest(path)==ref["hash"] and fold["training_end"]==a.DAYS[train.stop-1]
                and fold["calibration_end"]==a.DAYS[cal.stop-1],"Unexpected model")
        model=lgb.Booster(model_file=str(path))
        m.check(model.feature_name()==u.NAMES,"Changed schema")
        def predict(period):
            data=fields[period].reshape(-1,len(d.LOCAL))[:,u.IDS]
            return model.predict(data,num_threads=4).reshape(-1,K,d.W)
        full,parts=calibrations(predict(cal),label[cal])
        for key,value in vars(full).items():
            m.check(abs(value-ref["calibration"][key])<1e-10,"Calibration drift")
        sl=slice(test.start-u.START,test.stop-u.START)
        raw[sl]=predict(test)
        p=raw[sl]
        np.testing.assert_allclose(full.apply(p),x[sl,...,3],atol=1e-11,rtol=0.)
        robust[sl]=x[sl,...,3]
        exclusions=[]
        for i,part in enumerate(parts):
            q=part.apply(p)
            robust[sl]=np.minimum(robust[sl],q)
            exclusions.append(dict(skip_from=a.DAYS[cal.start+10*i],skip_to=a.DAYS[cal.start+10*i+9],
                                   cutoff=needed(part),scale=vars(part),coverage=support(q)))
        meta[start]=dict(scale=vars(full),cutoff=needed(full),raw=support(p),calibrated=support(x[sl,...,3]),
                         consensus=support(robust[sl]),sensitivity=exclusions)
        print(start,needed(full),meta[start]["raw"]["days"],meta[start]["consensus"]["days"],flush=True)
    m.check(np.isfinite([raw,robust]).all() and version()==code,"Incomplete scores")
    final=meta[max(meta)]["cutoff"]
    for _,_,test in u.folds():
        p=raw[test.start-u.START:test.stop-u.START]
        meta[a.DAYS[test.start]]["descriptive_final_cutoff_days"]=int(((p>=final).sum(-1)>=4).any(1).sum())
    sha=d.train95.save(ROOT/"paths.npz",days=CALENDAR,assets=m.ASSETS,raw=raw,consensus=robust)
    m.atomic(ROOT/"mapping.json",json.dumps(dict(code=code,sha=sha,folds=meta),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
