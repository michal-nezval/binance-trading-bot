"""Descriptive placebo: retain asset counts each quarter and break signal-date matching."""
from collections import defaultdict
import csv
import json
import numpy as np
from selection110 import m,o,s,OUT,a,r,version


def matched(days,rows):
    actual=np.zeros(len(days))
    reference=np.zeros(len(days))
    assigned=defaultdict(list)
    by_day=defaultdict(dict)
    for row in rows:
        day,asset=row["day"],row["asset"]
        m.check(asset not in by_day[day],"Duplicate counterfactual")
        by_day[day][asset]=float(row["net"])
        if int(row["rank"])==1:
            assigned[day].append(asset)
    groups=defaultdict(list)
    for i,day in enumerate(days):
        if day in by_day:
            m.check(len(assigned[day])==1 and set(by_day[day])==set(m.ASSETS),"Unmatched alternatives")
            key=(day[:4],(int(day[5:7])-1)//3)
            groups[key].append((i,day,assigned[day][0]))
    n=unchanged=0
    for events in groups.values():
        n+=len(events)
        if len(set(k for i,d,k in events))==1:
            unchanged+=len(events)
        for i,d,k in events:
            actual[i]=by_day[d][k]
            reference[i]=sum(by_day[d][other] for _,_,other in events)/len(events)
    net=r.perf.bootstrap(actual,reference)["vs_price"]
    return dict(n=n,unchanged=unchanged,chosen=float(actual.sum()),matched=float(reference.sum()),
                difference=net,positive=int((actual-reference>1e-8).sum()))


def run():
    report=a.ready94.load(OUT/"result.json")
    file=OUT/"alternatives.csv"
    m.check(report["inputs"]==version() and report["files"]["alternatives"]==m.digest(file),"Stale study")
    with file.open(newline="") as src:
        rows=list(csv.DictReader(src))
    windows={"old_usdc":s.dates("2024-04-01",s.START),"prints":s.dates(s.START,s.END),
             "combined":s.dates("2024-04-01",s.END)}
    results={}
    for key,days in windows.items():
        results[key]={sc:matched(days,[row for row in rows if row["scenario"]==sc]) for sc in o.SCENARIOS}
        print(key,results[key]["normal"])
    doc=dict(source=m.digest(OUT/"result.json"),review=m.digest(m.BASE/"exposure110.py"),groups=results)
    m.atomic(OUT/"exposure.json",json.dumps(doc,indent=2))


if __name__=="__main__":
    run()
