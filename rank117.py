"""Freeze a high-score boundary using the earlier distribution of each model's leaders."""
import json
import numpy as np
import score116 as s
from score116 import a,d,u,m,o,K,CALENDAR

ROOT=m.BASE/"reports/rank117"
SPEC=json.loads((m.BASE/"plan117.json").read_text())
ARMS=("relative","absolute60")


def version():
    return dict(u.version(),**{k:m.digest(m.BASE/k) for k in ("plan117.json","rank117.py",
                "score116.py","reliability116.py","reports/separate116/fit.json",
                "reports/separate116/result.json","reports/separate116/audit.json")})


def thresholds(p):
    m.check(p.ndim==3 and ((0<=p)&(p<=1)).all(),"Bad scores")
    return np.quantile(p.max(-1),[.9,SPEC["quantile"]],method="higher")


def choose(p,cut):
    m.check(p.shape[:-1]==cut.shape and ((0<=cut)&(cut<=1)).all(),"Threshold mismatch")
    return {"relative":np.where(p>cut[...,None],p,0.),
            "absolute60":np.where(p>=.60,p,0.)}


def run():
    import lightgbm as lgb
    ROOT.mkdir(exist_ok=True,parents=True)
    code=version()
    audit=a.ready94.load(u.ROOT/"audit.json")
    m.check(audit["code"]==code["reliability116.py"] and audit["source"]==code["reports/separate116/result.json"],
            "Unverified forecasts")
    info=a.ready94.load(u.ROOT/"fit.json")
    x,_=s.read()
    fields=d.predictors()[:,:K]
    limits=np.full((len(CALENDAR),2),np.nan)
    records={}
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        fold=info["folds"][start]
        meta=fold["models"]["prob"]
        path=u.ROOT/start/"prob.txt"
        m.check(m.digest(path)==meta["hash"] and fold["training_end"]==a.DAYS[train.stop-1]
                and fold["calibration_start"]==a.DAYS[cal.start] and fold["calibration_end"]==a.DAYS[cal.stop-1]
                and fold["end"]==a.DAYS[test.stop-1],"Incorrect forecast clock")
        model=lgb.Booster(model_file=str(path))
        m.check(model.feature_name()==u.NAMES,"Incorrect columns")
        scale=a.Calibration(**meta["calibration"])
        def predict(period):
            raw=fields[period].reshape(-1,len(d.LOCAL))[:,u.IDS]
            values=model.predict(raw,num_threads=4)
            return scale.apply(values).reshape(-1,K,d.W)
        previous=predict(cal)
        lower,upper=thresholds(previous)
        part=slice(test.start-u.START,test.stop-u.START)
        limits[part]=lower,upper
        np.testing.assert_allclose(predict(test),x[part,...,3],atol=1e-14,rtol=0.)
        records[start]=dict(calibration_start=a.DAYS[cal.start],available=a.DAYS[cal.stop-1],
                            end=a.DAYS[test.stop-1],lower=float(lower),upper=float(upper),
                            observations=int(np.prod(previous.shape[:2])),
                            admitted=int((previous.max(-1)>upper).sum()))
    m.check(np.isfinite(limits).all() and version()==code,"Incomplete schedule")
    sha=d.train95.save(ROOT/"limits.npz",days=CALENDAR,limits=limits)
    m.atomic(ROOT/"thresholds.json",json.dumps(dict(code=code,sha=sha,folds=records),indent=2))
    print(records)


if __name__=="__main__":
    m.lower_priority()
    run()
