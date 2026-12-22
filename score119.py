"""Audit 60% cash results before and after the original and deletion calibrations."""
import json
import numpy as np
from mapping119 import ROOT,ARMS,m,d,a,s,K,CALENDAR,u,breadth,version,c

z=c.z
o=c.o


def inputs():
    path=ROOT/"paths.npz"
    info=a.ready94.load(ROOT/"mapping.json")
    m.check(info["code"]==version() and info["sha"]==m.digest(path),"Wrong calibration")
    x,y=s.read()
    with np.load(path,allow_pickle=False) as src:
        m.check(tuple(src["days"])==CALENDAR and tuple(src["assets"])==m.ASSETS,"Bad clock")
        scores=dict(raw=src["raw"],calibrated=x[...,3],consensus=src["consensus"])
    m.check((scores["consensus"]<=scores["calibrated"]).all(),"Invalid consensus")
    for p in scores.values():
        hits=breadth(p)
        m.check(np.array_equal(p[hits].argmax(1),scores["raw"][hits].argmax(1)),"Ranking changed")
    return scores,x[...,5],y


def replay(days,p,prior,files):
    masked=np.where(breadth(p)[...,None],p,0.)
    args=days,masked,prior,np.ones(len(days)),files
    main=z.replay(*args)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
    alt=z.replay(*args,skip=skip)
    return {sc:(main["absolute60",sc],alt["absolute60",sc]) for sc in o.SCENARIOS}


def evaluate(name,sl,scores,prior,y,files,base,orders,daily):
    days=CALENDAR[sl]
    arms={}
    results={}
    for arm,p in scores.items():
        accounts=replay(days,p[sl],prior[sl],files)
        scenarios={}
        wins=y[sl,...,0]>u.BARRIER
        stats=dict(brier=float(np.mean((p[sl]-wins)**2))) if arm!="consensus" else {}
        for sc,(acc,alt) in accounts.items():
            first,other=acc.summary(),alt.summary()
            if arm=="calibrated":
                ref=base["periods"][name]["scenarios"][sc]["arms"]["absolute60_prob"]
                m.check(first==ref["all"] and other==ref["ex3"],"Changed 118 replay")
            scenarios[sc]=dict(all=first,ex3=other,removed=alt.excluded)
            for tag,account in (("all",acc),("ex3",alt)):
                orders.extend((name,arm,sc,tag,*row) for row in account.orders)
                daily.extend((name,arm,sc,tag,k,v) for k,v in account.daily.items())
        acc=accounts["normal"][0]
        results[arm]=list(acc.daily.values())
        stats["scenarios"]=scenarios
        arms[arm]=stats
    bounds=s.sim.perf.bootstrap(results["raw"],results["calibrated"])
    bounds["vs_calibrated"]=bounds.pop("vs_price")
    passed=all(v["low"]>0 for v in bounds.values()) and all(
        row["net"]>0 and row["active_days"]>=30 and not (row["halt"] or row["residual"])
        for scenario in arms["raw"]["scenarios"].values() for row in (scenario["all"],scenario["ex3"]))
    return dict(passed=bool(passed),arms=arms,bounds=bounds)


def run():
    scores,prior,y=inputs()
    base=a.ready94.load(c.ROOT/"result.json")
    m.check(base["code"]==c.version(),"Wrong reference")
    files=s.sim.tape.manifest()
    orders=[]
    daily=[]
    periods={}
    for name,sl in s.PERIODS.items():
        periods[name]=evaluate(name,sl,scores,prior,y,files,base,orders,daily)
        for k,r in periods[name]["arms"].items():
            stats=r["scenarios"]["normal"]
            print(name,k,stats["all"]["filled"],stats["all"]["net"],stats["ex3"]["net"],flush=True)
    m.save_csv(ROOT/"orders.csv","period arm scenario sample day minute asset score rank_score prior cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","period arm scenario sample day net",daily)
    report=dict(passed=all(v["passed"] for v in periods.values()),periods=periods,
                code=m.digest(m.BASE/"score119.py"),
                files={f:m.digest(ROOT/f) for f in ("orders.csv","daily.csv","mapping.json")})
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
