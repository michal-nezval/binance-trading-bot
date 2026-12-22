"""Reproduce forecasts from saved models and reconcile all account journals."""
import csv
import json
from collections import defaultdict
import numpy as np
import archives122 as src
import long122 as l
from long122 import a,m,d,t,q,ROOT,LONG,HISTORY,BOUNDARY


def forecasts():
    import lightgbm as lgb
    scores=src.inputs()
    meta=a.ready94.load(ROOT/"fit.json")["folds"]
    x,y=l.read()
    count=0
    for train,cal,test in l.folds():
        start=l.DAYS[test.start]
        item=meta[start]
        path=ROOT/(start+".txt")
        m.check(train.stop+1==cal.start and cal.stop+1==test.start and
                item["last"]==l.DAYS[train.stop-1] and item["cal_last"]==l.DAYS[cal.stop-1] and
                item["hash"]==m.digest(path) and count==(test.start-l.START)*t.K*d.W,"Wrong timeline")
        model=lgb.Booster(model_file=str(path))
        m.check(model.feature_name()==list(l.f.SCHEMA[q.M]),"Wrong inputs")
        def predict(sl):
            return model.predict(x[sl].reshape(-1,62),num_threads=4).reshape(-1,t.K,d.W)
        full,parts=l.g.calibrations(predict(cal),y[cal,...,0]>l.u.BARRIER)
        m.check(vars(full)==item["scale"] and [vars(v) for v in parts]==item["sensitivity"],"Calibration drift")
        raw=predict(test)
        p=full.apply(raw)
        agree=np.minimum.reduce([p]+[v.apply(raw) for v in parts])
        expected=np.stack((raw,p,agree),axis=-1)
        saved=scores[test.start-l.START:test.stop-l.START]
        np.testing.assert_allclose(saved,expected,rtol=0.,atol=1e-14)
        count+=raw.size
    m.check(count==len(HISTORY)*t.K*d.W,"Missing forecasts")
    return count


def reconcile(old):
    prefix="old_" if old else ""
    file="old.json" if old else "result.json"
    code="old122.py" if old else "score122.py"
    report=a.ready94.load(ROOT/file)
    m.check(report["code"]==m.digest(m.BASE/code) and
            all(m.digest(ROOT/k)==v for k,v in report["files"].items()),"Wrong results")
    def groups(name):
        out=defaultdict(list)
        with (ROOT/(prefix+name+".csv")).open(newline="") as stream:
            for r in csv.DictReader(stream):
                key=r.get("period","old"),r["rule"],r.get("model",LONG),r["scenario"],r["sample"]
                out[key].append(r)
        return out
    daily=groups("daily")
    orders=groups("orders")
    calendar={"old":HISTORY[:BOUNDARY]} if old else {k:a.DAYS[sl] for k,sl in t.WINDOWS.items()}
    if not old:
        calendar["continuous"]=a.DAYS
    checked=0
    for name,dates in calendar.items():
        for rule in ("calibrated","consensus"):
            arms=({LONG:report["results"][rule]} if old else
                  report["periods"][name]["accounts"][rule]["arms"])
            for arm,scenarios in arms.items():
                for sc,summary in scenarios.items():
                    for tag in ("all","ex3"):
                        key=name,rule,arm,sc,tag
                        rows=daily.pop(key)
                        tx=orders.pop(key,[])
                        rec=summary[tag]
                        m.check([r["day"] for r in rows]==list(dates) and len(tx)==rec["submitted"] and
                                sum(r["filled"]=="True" for r in tx)==rec["filled"],"Bad account dates or count")
                        net=dict.fromkeys(dates,0.)
                        for r in tx:
                            m.check(tag=="all" or r["day"] not in summary["omitted"],"Excluded order")
                            net[r["day"]]+=float(r["net"])
                        np.testing.assert_allclose(list(net.values()),[float(r["net"]) for r in rows],atol=1e-8,rtol=0.)
                        m.check(abs(sum(net.values())-rec["net"])<1e-7,"Wrong P&L")
                        checked+=1
    m.check(not daily and not orders,"Unexpected account")
    return checked


if __name__=="__main__":
    m.lower_priority()
    journals=reconcile(True)+reconcile(False)
    stats=dict(journals=journals,forecasts=forecasts(),code=m.digest(m.BASE/"audit122.py"),
               files={k:m.digest(ROOT/k) for k in ("fit.json","result.json","old.json")})
    m.atomic(ROOT/"audit.json",json.dumps(stats,indent=2))
    print(stats)
