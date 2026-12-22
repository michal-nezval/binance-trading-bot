"""Ex-post accounting only. Resolve whether later falls are the same coin or the same hour."""
import csv
import json
from collections import defaultdict
from score132 import PAIRS,ROOT,WINDOWS,m,a,b


def timing(days,events,x,y):
    bins=defaultdict(list)
    for day in days:
        if (day,x) not in events:
            continue
        first=events[day,y]
        last=events[day,x]
        delay=int(last["minute"])-int(first["minute"])
        if delay:
            key=("within_hour" if delay<=60 else "later_day","same" if first["asset"]==last["asset"] else "different")
            bins[key].append((delay,float(last["net"])-float(first["net"])))
    return {duration+"_"+asset:dict(days=len(v),gain=sum(r[1] for r in v),positive=sum(r[1]>0 for r in v))
            for (duration,asset),v in bins.items()}


def prior():
    folder=m.BASE/"reports/recovery131"
    info=a.ready94.load(folder/"result.json")
    m.check(a.ready94.load(folder/"audit.json")["source"]==m.digest(folder/"result.json") and
            m.digest(folder/"orders.csv")==info["files"]["orders.csv"],"Unverified prior")
    orders=defaultdict(list)
    with (folder/"orders.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            if r["sample"]=="standard" and r["scenario"]=="normal" and r["day"]>="2026-01-01":
                orders[r["arm"]].append(r)
    deep={r["day"]:r for r in orders["deep"]}
    result={}
    for arm in ("size","shape"):
        bins=defaultdict(list)
        for r in orders[arm]:
            event=deep.get(r["day"])
            if event is None:
                key="other_days"
            else:
                diff=int(r["minute"])-int(event["minute"])
                key="before" if diff<0 else "after" if diff>0 else "same"
                m.check(diff!=0 or event["asset"]==r["asset"],"Wrong coin")
            bins[key].append(float(r["net"]))
        result[arm]={k:dict(n=len(v),total=sum(v)) for k,v in bins.items()}
    result["deep"]=dict(n=len(deep),total=sum(float(r["net"]) for r in deep.values()))
    return result


def run():
    report=a.ready94.load(ROOT/"result.json")
    m.check(a.ready94.load(ROOT/"audit.json")["source"]==m.digest(ROOT/"result.json") and
            report["files"]["events.csv"]==m.digest(ROOT/"events.csv"),"Invalid events")
    events={(r["day"],r["arm"]):r for r in b.rows("events.csv")}
    out={}
    for w,days in WINDOWS.items():
        out[w]={}
        for x,y in PAIRS:
            key=x+"_vs_"+y
            bins=timing(days,events,x,y)
            ref=report["periods"][w]["attribution"][key]["later"]
            m.check(sum(v["days"] for v in bins.values())==ref["days"] and
                    abs(sum(v["gain"] for v in bins.values())-ref["delta"])<1e-8,"Attribution mismatch")
            out[w][key]=bins
    rec=dict(periods=out,year2026=prior(),code=m.digest(m.BASE/"timing132.py"),
             source=m.digest(ROOT/"result.json"),prior=m.digest(ROOT.parent/"recovery131/result.json"))
    m.atomic(ROOT/"timing.json",json.dumps(rec,indent=2))
    print(out["combined"],rec["year2026"])


if __name__=="__main__":
    run()
