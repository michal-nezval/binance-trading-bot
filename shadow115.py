"""Create genuinely earlier forecasts of the unchanged downside model for calibration."""
import json
import numpy as np
import score114 as r
from score114 import h,s,w,a,d,m,o,K,DAYS

ROOT=m.BASE/"reports/shadow115"
SPEC=json.loads((m.BASE/"plan115.json").read_text())
START=a.DAYS.index(SPEC["starts"][0])
EARLY=a.DAYS[START:d.START]


def version():
    return dict(h.version(),**{k:m.digest(m.BASE/k) for k in ("plan115.json","shadow115.py",
                "score114.py","reports/downside114/result.json","reports/downside114/fit.json")})


def folds():
    starts=[a.DAYS.index(t) for t in SPEC["starts"]]+[d.START]
    for i,j in zip(starts[:-1],starts[1:],strict=True):
        cal=slice(i-1-w.SPEC["calibration_days"],i-1)
        fit=slice(0,cal.start-1)
        m.check(60<=fit.stop<cal.start<cal.stop<i<j<=d.START,"Bad historical split")
        yield fit,cal,slice(i,j)


def control():
    report=a.ready94.load(h.ROOT/"result.json")
    m.check(report["code"]==m.digest(m.BASE/"score114.py") and
            all(m.digest(h.ROOT/k)==v for k,v in report["files"].items()),"Changed baseline")
    risk,old,_=r.read()
    return r.paired(old,risk)[0][r.PRIMARY],report


def run():
    code=version()
    control()
    y=w.labels()[:d.START].copy()
    x=d.predictors()[:d.START,:K].copy()
    scores=np.full((len(EARLY),K,d.W),np.nan)
    meta={}
    for train,cal,test in folds():
        day=a.DAYS[test.start]
        folder=ROOT/day
        folder.mkdir(exist_ok=True,parents=True)
        past=y[:cal.stop]
        old,base=w.forecast(x,train,cal,test,past,h.CONTROL,folder)
        risk,extra=h.forecast(x,past,train,cal,test,folder)
        revised,_=r.update(old,risk,base["means"])
        scores[test.start-START:test.stop-START]=revised[...,4]
        meta[day]=dict(trained_through=a.DAYS[train.stop-1],calibration_start=a.DAYS[cal.start],
                       calibration_end=a.DAYS[cal.stop-1],end=a.DAYS[test.stop-1],base=base,risk=extra)
        print(day,flush=True)
    m.check(np.isfinite(scores).all() and version()==code,"Incomplete or mixed inputs")
    sha=d.train95.save(ROOT/"early.npz",days=EARLY,assets=m.ASSETS,ev=scores)
    m.atomic(ROOT/"fit.json",json.dumps(dict(code=code,folds=meta,signals=sha),indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
