"""Audit the entire probability stream and report reliability by fold and concentration in time."""
import json
import numpy as np
import score116 as s
from score116 import a,u,d,m,ROOT,CALENDAR


def bands(p,realized,days):
    m.check(p.shape==realized.shape and len(p)==len(days) and np.isfinite(p).all()
            and ((p>=0)&(p<=1)).all(),"Wrong prediction panel")
    index=np.searchsorted(a.BIN_EDGES[1:-1],p,side="right")
    rows=[]
    for i,(lo,hi) in enumerate(zip(a.BIN_EDGES[:-1],a.BIN_EDGES[1:],strict=True)):
        mask=index==i
        count=mask.sum((1,2))
        used=count>0
        if not used.any():
            continue
        def averages(x):
            sums=(mask*x).sum((1,2))
            return [float(sums.sum()/count.sum()),float((sums[used]/count[used]).mean())]
        prediction=averages(p)
        frequency=averages(realized)
        peak=int(count.argmax())
        rows.append((lo,hi,int(count.sum()),int(used.sum()),days[peak],int(count[peak]),
                     prediction[0],frequency[0],prediction[1],frequency[1]))
    m.check(sum(row[2] for row in rows)==p.size,"Missing scores")
    return rows


def run():
    import lightgbm as lgb
    info=a.ready94.load(ROOT/"fit.json")
    report=a.ready94.load(ROOT/"result.json")
    for folder,files in ((m.BASE,report["code"]),(ROOT,report["files"])):
        m.check(all(m.digest(folder/key)==sha for key,sha in files.items()),"Changed simulation")
    x,y=s.read()
    fields=d.predictors()[:,:s.K]
    output=[]
    top=[]
    for _,cal,test in u.folds():
        start=a.DAYS[test.start]
        part=slice(test.start-u.START,test.stop-u.START)
        entry=info["folds"][start]
        m.check(entry["calibration_end"]==a.DAYS[cal.stop-1],"Calibration mismatch")
        for key,meta in entry["models"].items():
            m.check(m.digest(ROOT/start/(key+".txt"))==meta["hash"],"Changed model")
        model=lgb.Booster(model_file=str(ROOT/start/"prob.txt"))
        ids=[d.LOCAL.index(name) for name in model.feature_name()]
        m.check(ids==u.IDS,"Wrong feature schema")
        z=fields[test].reshape(-1,len(d.LOCAL))[:,ids]
        raw=model.predict(z,num_threads=4)
        scale=a.Calibration(**entry["models"]["prob"]["calibration"])
        pred=scale.apply(raw).reshape(x[part].shape[:-1])
        np.testing.assert_allclose(pred,x[part,...,3],atol=1e-14,rtol=0.)
        wins=y[part,...,0]>u.BARRIER
        output.extend((start,*row) for row in bands(pred,wins,CALENDAR[part]))
        top.append((start,float(pred.max()),int((pred>=.60).sum())))
    for key,part in s.PERIODS.items():
        p=x[part,...,3]
        output.extend((key,*row) for row in bands(p,y[part,...,0]>u.BARRIER,CALENDAR[part]))
    path=ROOT/"calibration.csv"
    m.save_csv(path,"period lower upper rows days busiest_day busiest_rows predicted actual day_predicted day_actual",output)
    # Descriptive only, after seeing the score histogram. Never used as a trade cutoff.
    pred=x[...,3]
    mask=pred>=.6
    counts=mask.sum((1,2))
    peak=int(counts.argmax())
    other=mask.copy()
    other[peak]=False
    actual=y[...,0]>u.BARRIER
    stats=dict(coverage=top,rows=int(mask.sum()),days=int((counts>0).sum()),
               peak=CALENDAR[peak],peak_rows=int(counts[peak]),avg=float(pred[mask].mean()),
               actual=float(actual[mask].mean()),ex_peak=float(actual[other].mean()),
               equal_day=float(((actual&mask).sum((1,2))[counts>0]/counts[counts>0]).mean()))
    m.atomic(ROOT/"audit.json",json.dumps(dict(descriptive_60=stats,observations=pred.size,
             source=m.digest(ROOT/"result.json"),calibration=m.digest(path),
             code=m.digest(m.BASE/"reliability116.py")),indent=2))
    print(stats)


if __name__=="__main__":
    m.lower_priority()
    run()
