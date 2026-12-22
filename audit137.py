"""Reconcile serialized account days and assess the contribution of the marginal budget."""
import csv
import json
from collections import defaultdict
import numpy as np
from score137 import ROOT,version,m,a,SIZES,RULES,r,e


def rows(name):
    with (ROOT/name).open(newline="") as src:
        yield from csv.DictReader(src)


def verify(info):
    daily=defaultdict(dict)
    orders=defaultdict(dict)
    calendar=e.prior.r.schedule()
    for name in ("orders.csv","daily.csv"):
        for t in rows(name):
            key=t["window"],t["scenario"],t["arm"],t["sample"]
            records=daily[key] if name=="daily.csv" else orders[key]
            m.check(t["day"] not in records,"Repeated day")
            records[t["day"]]=float(t["net"]) if name=="daily.csv" else t
    n=filled=0
    results={}
    for w,days in e.prior.WINDOWS.items():
        results[w]={}
        for sc in RULES:
            result=info["groups"][w][sc]
            by_arm={arm:orders[w,sc,arm,"standard"] for arm in SIZES}
            for arm,size in SIZES.items():
                reference=result["arms"][arm]
                full=daily[w,sc,arm,"standard"]
                m.check(sorted(full,key=full.get,reverse=True)[:3]==reference["ex3"]["omitted"],"Bad exclusions")
                for tag,rec in reference.items():
                    key=w,sc,arm,tag
                    net=daily.pop(key)
                    tx=orders.pop(key)
                    expected=[d for d in days if "broad3" in calendar.get(d,{}) and d not in rec["omitted"]]
                    m.check(tuple(net)==tuple(days) and list(tx)==expected,"Calendar mismatch")
                    cash=10000.
                    paid=0.
                    for d in days:
                        if d in tx:
                            v=tx[d]
                            cap=float(v["cap"])
                            spent=float(v["paid"])
                            m.check((int(v["minute"]),m.ASSETS.index(v["asset"]))==calendar[d]["broad3"] and
                                    abs(cap-size*min(1.,cash/10000))<1e-8 and 0<=spent<=cap,"Bad order")
                            paid+=spent
                            filled+=int(spent>0)
                            m.check(abs(net[d]-float(v["net"]))<1e-8,"Bad return")
                        else:
                            m.check(net[d]==0,"Phantom trade")
                        cash+=net[d]
                    m.check(abs(cash-10000-rec["net"])<1e-7 and abs(paid-rec["paid"])<1e-7,"Ledger mismatch")
                    n+=1
            base=by_arm["base"]
            diffs={d:float(v["net"])-float(base[d]["net"]) for d,v in by_arm["split"].items()}
            deltas=sorted(diffs.values(),reverse=True)
            results[w][sc]=dict(increment=sum(deltas),without_best_three_differences=sum(deltas[3:]),
                    best=max(diffs,key=diffs.get),worst=min(diffs,key=diffs.get),
                    changed_time=sum(v["age"]!=base[d]["age"] for d,v in by_arm["split"].items()))
            m.check(abs(sum(deltas)-result["bounds"]["vs_base"]["net"])<1e-7,"Increment mismatch")
    m.check(not orders and not daily and filled==info["checked"],"Incomplete ledgers")
    return n,results


def run():
    path=ROOT/"result.json"
    info=a.ready94.load(path)
    m.check(info["code"]==version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad results")
    n,results=verify(info)
    doc=dict(accounts=n,results=results,source=m.digest(path),code=m.digest(m.BASE/"audit137.py"))
    m.atomic(ROOT/"audit.json",json.dumps(doc,indent=2))
    print(n,results["combined"])


if __name__=="__main__":
    m.lower_priority()
    run()
