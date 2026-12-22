"""Exploratory follow-up only, after the opportunity histogram. Keep original probabilities."""
import csv
import json
import numpy as np
import score117 as z
from score117 import ROOT,CALENDAR,ARMS,m,d,a,o,s


def admit(p,cut,arm):
    active=p>=.60 if arm=="absolute60" else p>cut[:,None,None]
    return (active.sum(-1)>=d.W//2)


def overlap():
    path=m.BASE/"reports/shocks104/orders.csv"
    with path.open(newline="") as src:
        days={r["day"] for r in csv.DictReader(src) if r["arm"]=="immediate"
              and r["scenario"]=="normal" and r["variant"]=="standard"}
    m.check(len(days)==55,"Wrong reference days")
    return days,m.digest(path)


def run():
    x,y,net,limits=z.inputs()
    p=x[...,3]
    files=s.sim.tape.manifest()
    prior,sha=overlap()
    audit=a.ready94.load(ROOT/"audit.json")
    m.check(audit["report"]==m.digest(ROOT/"result.json"),"Changed selection report")
    result={}
    orders=[]
    for arm in ARMS:
        eligible=admit(p,limits[:,1],arm)
        check=audit["paths"][arm]["equal_clock"]["half_or_more"]
        m.check(int(eligible.sum())==check["clocks"] and int(eligible.any(1).sum())==check["days"],
                "Mismatched breadth")
        # Zero the entire clock if fewer than four assets qualify. Remaining scores stay unchanged.
        masked=np.where(eligible[...,None],p,0.)
        records={}
        for period,sl in s.PERIODS.items():
            days=CALENDAR[sl]
            args=days,masked[sl],x[sl,...,5],limits[sl,1],files
            main=z.replay(*args)
            removed={key:tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3])
                     for key,acc in main.items()}
            alt=z.replay(*args,skip=removed)
            no_peak=z.replay(*args,skip={key:("2026-12-05",) for key in main})
            scenarios={}
            for sc in o.SCENARIOS:
                acc=main[arm,sc]
                row=acc.summary()
                row["ex3"]=alt[arm,sc].summary()["net"]
                row["without_peak"]=no_peak[arm,sc].summary()["net"]
                row["same_day_104"]=sum(v for day,v in acc.daily.items() if day in prior)
                row["common_days"]=len({day for day,*_ in acc.orders}&prior)
                row["omitted"]=removed[arm,sc]
                row["monthly"]={k:sum(v for day,v in acc.daily.items() if day[:7]==k)
                                for k in sorted({day[:7] for day,*_ in acc.orders})}
                scenarios[sc]=row
                orders.extend((arm,period,sc,*entry) for entry in acc.orders)
            records[period]=scenarios
            print(arm,period,[(sc,v["active_days"],v["filled"],round(v["net"],2),round(v["ex3"],2))
                               for sc,v in scenarios.items()],scenarios["normal"]["monthly"])
        result[arm]=records
    m.save_csv(ROOT/"breadth.csv","arm period scenario day minute asset score p_clear prior cap filled net",orders)
    m.atomic(ROOT/"breadth.json",json.dumps(dict(exploratory=True,arms=result,reference104=sha,
          audit=m.digest(ROOT/"audit.json"),code=m.digest(m.BASE/"breadth117.py"),
          orders=m.digest(ROOT/"breadth.csv")),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
