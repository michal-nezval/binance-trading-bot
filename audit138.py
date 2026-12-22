"""Independently verify anchor, retest clocks and all serialized event accounts."""
from collections import defaultdict
import csv
import json
import numpy as np
from score138 import ROOT,m,a,h,WINDOWS,ARMS,RULES,version


def rows(name):
    with (ROOT/name).open(newline="") as src:
        yield from csv.DictReader(src)


def check_anchor(events):
    n=0
    for d,g in events.items():
        if "immediate" not in g:
            continue
        t,k=g["immediate"]
        x,_=m.candles(d,m.ASSETS[k])
        pre=x[t-16,3]
        anchor=x[t-15:t]
        m.check(x[t-1,3]>=pre*1.03 and anchor[:,5].sum()>=50000 and
                x[t-1,3]>anchor[:,5].sum()/anchor[:,4].sum(),"Impulse mismatch")
        expected={}
        cumulative=x[t-15:t+60,4:6].cumsum(0)
        for j in range(1,13):
            end=t+j*5
            mark=x[end-1,3]
            if mark<=pre:
                break
            if not np.any(x[end-5:end,5]>0):
                continue
            base,quote=cumulative[14+j*5]
            if mark<=quote/base:
                expected.setdefault("pullback",(end,k))
            elif "pullback" in expected:
                expected["reclaim"]=end,k
                break
        for arm in ("pullback","reclaim"):
            m.check(g.get(arm)==expected.get(arm),"Wrong anchored VWAP clock")
        n+=1
    return n


def accounts(events,info):
    daily=defaultdict(dict)
    orders=defaultdict(dict)
    for name in ("orders.csv","daily.csv"):
        for t in rows(name):
            key=tuple(t[k] for k in ("window","scenario","arm","sample"))
            group=daily[key] if name=="daily.csv" else orders[key]
            m.check(t["day"] not in group,"Repeated day")
            group[t["day"]]=float(t["net"]) if name=="daily.csv" else t
    count=trades=0
    for w,days in WINDOWS.items():
        for sc in RULES:
            for arm in ARMS:
                ref=info["periods"][w]["scenarios"][sc]["arms"][arm]
                full=daily[w,sc,arm,"standard"]
                m.check(sorted(full,key=full.get,reverse=True)[:3]==ref["ex3"]["omitted"],"Wrong exclusion")
                for tag,rec in ref.items():
                    key=w,sc,arm,tag
                    net=daily.pop(key)
                    tx=orders.pop(key,{})
                    expected=[d for d in days if arm in events[d] and d not in rec["omitted"] and
                              (not rec["halt"] or d<=rec["halt"].split()[-1])]
                    m.check(tuple(net)==tuple(days) and list(tx)==expected,"Calendar mismatch")
                    cash=10000.
                    for d in days:
                        if d in tx:
                            v=tx[d]
                            m.check((int(v["minute"]),m.ASSETS.index(v["asset"]))==events[d][arm] and
                                    abs(float(v["cap"])-min(125.,cash*.0125))<1e-8 and
                                    abs(net[d]-float(v["net"]))<1e-8,"Bad order")
                            trades+=int(v["filled"]=="True")
                        else:
                            m.check(net[d]==0,"Phantom trade")
                        cash+=net[d]
                    m.check(abs(cash-10000-rec["net"])<1e-7 and len(tx)==rec["submitted"],"Ledger mismatch")
                    count+=1
    m.check(not daily and not orders and trades==info["checked"],"Incomplete ledgers")
    return count


def run():
    path=ROOT/"result.json"
    info=a.ready94.load(path)
    m.check(info["code"]==version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad results")
    events=h.read()
    for d,g in events.items():
        both=[g[k] for k in ("shock","reclaim") if k in g]
        m.check(g.get("either")==min(both,key=lambda v:v[0],default=None),"Wrong priority")
    report=dict(accounts=accounts(events,info),impulses=check_anchor(events),source=m.digest(path),
                code=m.digest(m.BASE/"audit138.py"))
    m.atomic(ROOT/"audit.json",json.dumps(report,indent=2))
    print(report)


if __name__=="__main__":
    m.lower_priority()
    run()
