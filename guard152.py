"""Only earlier positive cross-sectional maxima are used to estimate excess optimism."""
import json
import numpy as np
import score151 as s
from score151 import u,TEST,CLOCK,m,e,LOAD

ROOT=m.BASE/"reports/guard152"
ARMS=s.ARMS


def version():
    return dict(s.version(),**{k:m.digest(m.BASE/k) for k in ("guard152.py","plan152.json",
            "reports/hour151/result.json","reports/hour151/audit.json")})


def evidence():
    ref=LOAD(s.ROOT/"result.json")
    audit=LOAD(s.ROOT/"audit.json")
    m.check(audit["source"]==m.digest(s.ROOT/"result.json") and ref["code"]==s.version()
            and all(m.digest(s.ROOT/k)==v for k,v in ref["files"].items()),"Unverified 151")
    return ref


def maxima(scores):
    m.check(scores.ndim==3 and scores.shape[-1]==8 and np.isfinite(scores).all(),"Bad axes")
    peak=scores.max(axis=2)
    i,j=np.nonzero(peak>0)
    k=scores[i,j].argmax(axis=1)
    return i,j,k


def guard(scores,net):
    m.check(scores.shape==net.shape and np.isfinite(net).all(),"Missing labels")
    idx=maxima(scores)
    i=idx[0]
    count=np.bincount(i,minlength=len(net))
    sums=np.bincount(i,weights=scores[idx]-net[idx],minlength=len(net))
    active=count>0
    daily=sums[active]/count[active]
    n=len(daily)
    mean=float(daily.mean()) if n else None
    penalty=max(0.,float((daily.sum()-daily.min())/(n-1))) if n>=3 else None
    return dict(active=n,count=len(i),bias=mean,penalty=penalty)


def apply(scores,penalty):
    if penalty is None:
        return np.zeros_like(scores)
    m.check(np.isfinite(penalty) and penalty>=0,"Improper correction")
    return scores-penalty


def predict(split,x,meta):
    import lightgbm as lgb
    vals={}
    folder=s.ROOT/split.start
    for name in ("gross","fill","direct","prob"):
        path=folder/(name+".txt")
        m.check(m.digest(path)==meta[name],"Changed booster")
        model=lgb.Booster(model_file=str(path))
        m.check(model.feature_name()==list(u.NAMES),"Feature drift")
        vals[name]=model.predict(x.reshape(-1,len(u.NAMES)),num_threads=4).reshape(x.shape[:-1])
    factored=u.combine(vals["fill"],vals["gross"]*u.risk(x))
    prob=u.d.a.Calibration(**meta["calibration"]).apply(vals["prob"])
    return np.stack((factored,vals["direct"]*u.CAP,prob),axis=-1)


def run():
    code=version()
    evidence()
    ROOT.mkdir(exist_ok=True,parents=True)
    net,_=u.labels()
    x=u.predictors()
    fit=LOAD(s.ROOT/"fit.json")
    m.check(fit["code"]==u.version(),"Changed fit")
    records=[]
    guards={}
    for sp in u.FOLDS:
        row=fit["folds"][sp.start]
        c=sp.calibration
        m.check(c.start==sp.fit.stop+1 and c.stop==sp.test.start-1 and c.stop-c.start==45
                and row["fit_end"]==u.DAYS[c.start-2] and row["cal_end"]==u.DAYS[c.stop-1],"Future leak")
        z=predict(sp,x[c],row)
        out=guards[sp.start]={}
        for col,arm in enumerate(ARMS):
            scores=z[...,col]
            out[arm]=guard(scores,net[c])
            for i,j,k in zip(*maxima(scores)):
                records.append((sp.start,arm,u.DAYS[c.start+i],int(CLOCK[j]),m.ASSETS[k],
                                scores[i,j,k],z[i,j,k,2],net[c.start+i,j,k]))
        print(sp.start,out,flush=True)
    m.check(code==version(),"Changed evidence")
    path=ROOT/"calibration.csv"
    m.save_csv(path,"start arm day minute asset forecast probability net",records)
    m.atomic(ROOT/"guard.json",json.dumps(dict(code=code,sha=m.digest(path),guards=guards),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
