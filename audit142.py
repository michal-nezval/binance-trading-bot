"""Reconcile per-leg orders with daily cash and decompose paired differences."""
from collections import defaultdict
import csv
import json
import math
import score142 as z
from score142 import ROOT,m,e,LOAD,b,WINDOWS


def rows(k):
    with (ROOT/k).open(newline="") as src:
        for r in csv.DictReader(src):
            yield (r["window"],r["scenario"],r["arm"],r["tag"]),r


def run():
    report=LOAD(ROOT/"result.json")
    m.check(report["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in report["files"].items()),
            "Changed scores")
    events=LOAD(z.data.s.OUT/"selection.json")
    orders=defaultdict(list)
    for k,r in rows("orders.csv"):
        orders[k,r["day"]].append(r)
    returns=defaultdict(dict)
    for k,r in rows("daily.csv"):
        m.check(r["day"] not in returns[k],"Duplicate day")
        returns[k][r["day"]]=float(r["net"])
    count=0
    for k,pnl in returns.items():
        w,sc,arm,tag=k
        n,_,size=b.ARMS[arm]
        stats=report["groups"][w][sc]["arms"][arm][tag]
        m.check(tuple(pnl)==tuple(WINDOWS[w]),"Day order")
        paid=[]
        cash=e.q.INITIAL
        for day,net in pnl.items():
            items=orders.pop((k,day),[])
            active=day in events and day not in stats["omitted"] and (not stats["halt"] or day<=stats["halt"][-10:])
            m.check([r["asset"] for r in items]==(events[day]["rank"][:n] if active else []),"Wrong portfolio")
            for r in items:
                e.match(float(r["cap"]),min(size/n,cash*(size/e.q.INITIAL)/n))
                m.check(int(r["minute"])==events[day]["minute"] and float(r["paid"])<=float(r["cap"]),
                        "Wrong clock or budget")
                if int(r["filled"]):
                    paid.append(float(r["paid"]))
                    count+=1
                else:
                    m.check(float(r["net"])==float(r["paid"])==0,"Unfilled cash")
            e.match(math.fsum(float(r["net"]) for r in items),net)
            cash+=net
        e.match(math.fsum(paid),stats["paid"])
        e.match(cash-e.q.INITIAL,stats["net"])
        m.check(len(paid)==stats["filled"],"Fill count")
    m.check(not orders and count==report["filled"] and len(returns)==224,"Missing records")
    effects={}
    for w,days in WINDOWS.items():
        effects[w]={}
        for sc in e.RULES:
            four,one=(returns[w,sc,k,"standard"] for k in ("four_learned","one_learned"))
            delta={d:four[d]-one[d] for d in days if d in events}
            best=max(delta,key=delta.get)
            worst=min(delta,key=delta.get)
            total=sum(delta.values())
            e.match(total,report["groups"][w][sc]["bounds"]["vs_one_learned"]["net"])
            effects[w][sc]=dict(total=total,better=sum(x>1e-8 for x in delta.values()),
                best=best,best_effect=delta[best],without_best=total-delta[best],worst=worst,
                worst_effect=delta[worst],without_worst=total-delta[worst])
        print(w,effects[w]["normal"],effects[w]["combined_stress"])
    doc=dict(code=m.digest(m.BASE/"audit142.py"),source=m.digest(ROOT/"result.json"),
             verified=len(returns),fills=count,effects=effects)
    m.atomic(ROOT/"audit.json",json.dumps(doc,indent=2,allow_nan=False))


if __name__=="__main__":
    run()
