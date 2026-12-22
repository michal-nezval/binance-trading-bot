"""Verify out-of-time score reproduction, then isolate clock vs coin on identical decisions."""
import csv
import json
import numpy as np
import score120 as r
from score120 import t,h,u,m,d,a,s,LONG,SHORT,RICH,WINDOWS,ROOT


def check_scores(scores):
    import lightgbm as lgb
    info=a.ready94.load(ROOT/"fit.json")
    x,y=h.read()
    tested={LONG:0,SHORT:0}
    for arm,fit,cal,test in t.folds():
        name=arm+"-"+t.DAYS[test.start]
        path=ROOT/name/"model.txt"
        meta=info["folds"][name]
        m.check(meta["hash"]==m.digest(path) and meta["rows"]==len(x[fit])*t.K*d.W and
                meta["last"]==t.DAYS[fit.stop-1] and meta["cal_last"]==t.DAYS[cal.stop-1],
                "Incorrect model dates")
        model=lgb.Booster(model_file=str(path))
        m.check(model.feature_name()==list(h.NAMES),"Wrong schema")
        data=x[test].reshape(-1,len(h.NAMES))
        raw=model.predict(data,num_threads=4).reshape(-1,t.K,d.W)
        maps=[meta["scale"],*meta["sensitivity"]]
        converted=np.stack([a.Calibration(**v).apply(raw) for v in maps])
        base=t.OFFSET+(u.START if arm==SHORT else 0)
        ref=scores[arm][test.start-base:test.stop-base]
        np.testing.assert_allclose(raw,ref[...,0],rtol=0.,atol=1e-14)
        np.testing.assert_allclose(converted[0],ref[...,1],rtol=0.,atol=1e-14)
        np.testing.assert_allclose(converted.min(0),ref[...,2],rtol=0.,atol=1e-14)
        tested[arm]+=raw.size
    return tested


def counterfactual(data,net,i,j):
    """Fixed 125 USDC. Counterfactuals at the same timestamps, never a new account."""
    result={}
    for arm,x in data.items():
        chosen=x[i,j,:,2].argmax(1)
        value=net[i,j,chosen]
        result[arm]=dict(n=len(i),sum=float(value.sum()),wins=int((value>0).sum()))
    return result


def shared(left,right):
    days=sorted(left.keys()&right.keys())
    gap=np.array([left[k]-right[k] for k in days])
    return dict(days=days,net_rich=sum(left[k] for k in days),net_long=sum(right[k] for k in days),
                rich_better=int((gap>0).sum()),gap_without_best_day=float(gap.sum()-gap.max()) if days else None)


def run():
    report=a.ready94.load(ROOT/"result.json")
    m.check(report["code"]==m.digest(m.BASE/"score120.py") and
            all(m.digest(ROOT/k)==v for k,v in report["files"].items()),"Run changed")
    scores,_,_,net,_=r.read()
    counts=check_scores(scores)
    with (ROOT/"orders.csv").open(newline="") as src:
        rows=[row for row in csv.DictReader(src) if row["rule"]=="consensus"
              and row["scenario"]=="normal" and row["sample"]=="all"]
    results={}
    for key,period in WINDOWS.items():
        models=r.period_inputs(scores,period)
        days=a.DAYS[period]
        table={}
        pnl={}
        for arm,x in models.items():
            selected=[row for row in rows if row["period"]==key and row["model"]==arm]
            i=np.array([days.index(row["day"]) for row in selected],int)
            j=np.array([int(row["minute"])//5 for row in selected],int)
            k=np.array([m.ASSETS.index(row["asset"]) for row in selected],int)
            expected=x[i,j,:,2]
            m.check(np.all((expected>=.6).sum(1)>=4) and np.array_equal(expected.argmax(1),k),
                    "Bad order selection")
            table[arm]=counterfactual(models,net[period],i,j)
            pnl[arm]={}
            for row in selected:
                day=row["day"]
                pnl[arm][day]=pnl[arm].get(day,0.)+float(row["net"])
            ref=report["periods"][key]["accounts"]["consensus"]["arms"][arm]["normal"]["all"]
            m.check(abs(sum(pnl[arm].values())-ref["net"])<1e-7,"Daily imbalance")
        results[key]=dict(fixed_ticket=table,active=pnl)
        if RICH in models:
            results[key]["shared"]=shared(pnl[RICH],pnl[LONG])
    result=dict(reproduced=counts,periods=results,code=m.digest(m.BASE/"audit120.py"),
                evidence=m.digest(ROOT/"result.json"))
    m.atomic(ROOT/"audit.json",json.dumps(result,indent=2,allow_nan=False))
    print(counts,results["recent"]["fixed_ticket"],results["recent"]["shared"])


if __name__=="__main__":
    m.lower_priority()
    run()
