"""Verify feature provenance and predictions, then isolate day concentration of factor gains."""
import csv
import json
import numpy as np
import minute121
import score121 as r
from score121 import ROOT,SCHEMA,NEW,a,m,d,g,t,u,s,f


def verify_minutes():
    info=a.ready94.load(ROOT/"minutes.json")
    path=minute121.CACHE/"extra.npz"
    m.check(info["code"]==f.version() and info["script"]==m.digest(m.BASE/"minute121.py")
            and info["sha"]==m.digest(path),"Wrong minute reconstruction")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==t.DAYS and tuple(z["assets"])==m.ASSETS
                and tuple(z["fields"])==minute121.FIELDS,"Minute alignment")
        return z["values"][-len(a.DAYS):].copy()


def audit_scores(data):
    import lightgbm as lgb
    extra=verify_minutes()
    x=d.predictors()[:,:t.K]
    np.testing.assert_array_equal(x[...,f.ids(r.M)[32:]],extra)
    del extra
    info=a.ready94.load(ROOT/"fit.json")
    counts={arm:0 for arm in NEW}
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        fold=info["folds"][start]
        m.check(fold["fit_last"]==a.DAYS[train.stop-1] and fold["calibration_last"]==a.DAYS[cal.stop-1]
                and train.stop+1==cal.start and cal.stop+1==test.start,"Clock shift")
        for arm in NEW:
            meta=fold[arm]
            path=ROOT/start/(arm+".txt")
            m.check(m.digest(path)==meta["hash"],"Wrong model")
            model=lgb.Booster(model_file=str(path))
            m.check(model.feature_name()==list(SCHEMA[arm]),"Wrong inputs")
            fields=x[test].reshape(-1,len(d.LOCAL))[:,f.ids(arm)]
            raw=model.predict(fields,num_threads=4).reshape(-1,t.K,d.W)
            p=a.Calibration(**meta["scale"]).apply(raw)
            robust=np.minimum.reduce([p]+[a.Calibration(**v).apply(raw) for v in meta["sensitivity"]])
            saved=data[arm][test.start-u.START:test.stop-u.START]
            np.testing.assert_allclose(saved,np.stack((raw,p,robust),axis=-1),atol=1e-14,rtol=0.)
            counts[arm]+=raw.size
    return counts


def concentration(values,dates):
    i=int(values.argmax())
    return dict(total=float(values.sum()),largest_day=dates[i],largest=float(values[i]),
                without_largest=float(values.sum()-values[i]),
                without_three=float(np.sort(values)[:-3].sum()),changed=int((abs(values)>1e-7).sum()))


def run():
    report=a.ready94.load(ROOT/"result.json")
    m.check(report["code"]==m.digest(m.BASE/"score121.py") and
            all(m.digest(ROOT/k)==v for k,v in report["files"].items()),"Wrong results")
    counts=audit_scores(r.inputs()[0])
    with (ROOT/"orders.csv").open(newline="") as src:
        rows=[row for row in csv.DictReader(src) if row["scenario"]=="normal" and row["sample"]=="all"]
    results={}
    for rule in r.base.RULES:
        pnl={}
        clocks={}
        presence={}
        for arm in SCHEMA:
            grid=np.zeros(len(t.CALENDAR))
            selections=[]
            missing=0
            for row in rows:
                if row["rule"]!=rule or row["model"]!=arm:
                    continue
                grid[t.CALENDAR.index(row["day"])]+=float(row["net"])
                selections.append((row["day"],row["minute"],row["asset"]))
                missing+=row["book_present"]=="0"
            pnl[arm]=grid
            clocks[arm]=selections
            presence[arm]=dict(orders=len(selections),missing=missing)
            for period,sl in s.PERIODS.items():
                ref=report["periods"][period]["accounts"][rule]["arms"][arm]["normal"]["all"]
                m.check(abs(grid[sl].sum()-ref["net"])<1e-7,"Different daily net")
        details={k:concentration(v,t.CALENDAR) for k,v in r.effects(pnl).items()}
        results[rule]=dict(effect=details,presence=presence,minute_and_trade_same=clocks[r.M]==clocks[r.T])
        print(rule,details["book"],details["trades"],flush=True)
    m.atomic(ROOT/"audit.json",json.dumps(dict(results=results,reproduced=counts,
        evidence=m.digest(ROOT/"result.json"),minutes=m.digest(ROOT/"minutes.json"),
        code=m.digest(m.BASE/"audit121.py")),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
