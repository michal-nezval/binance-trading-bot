"""Reconcile every account and quantify the secondary broad3 finding."""
from collections import defaultdict,Counter
import json
import numpy as np
from score134 import ROOT,r,m,a,s,l,WINDOWS,SC,ARMS,OUTLIER,version


def cases():
    report=a.ready94.load(l.p.z.ROOT/"reaction.json")
    path=l.p.z.ROOT/"reaction.csv"
    m.check(report["sha"]==m.digest(path),"Wrong missed-event baseline")
    with path.open(newline="") as src:
        old={l.key(v):v for v in l.csv.DictReader(src)}
    totals=defaultdict(lambda:dict(n=0,hour=0.,five=0.,learned=0.))
    for v in l.read("events.csv"):
        key=l.key(v)
        if v["actual"]:
            now,hold=float(v["five"]),float(v["continuation"])
            delta=float(v["delta"])
            m.check((now if delta>0 else hold)==float(v["learned"]) and
                    abs((now-hold)/float(v["paid"])-float(v["actual"]))<1e-10,"Bad counterfactual")
        if key in old:
            other=old.pop(key)
            m.check(all(abs(float(other[k])-float(v[k]))<1e-8 for k in ("hour","five")),"Reaction mismatch")
            if int(other["alert"]):
                continue
            group=totals["missed" if int(other["deep"]) else "correct_clear"]
            group["n"]+=1
            for k in ("hour","five","learned"):
                group[k]+=float(v[k])
    m.check(not old and totals["missed"]["n"]==9,"Missed-case ledger")
    return totals


def accounts(info):
    txs=defaultdict(list)
    daily=defaultdict(dict)
    events=r.schedule()
    for name in ("orders","daily"):
        for t in l.read(name+".csv"):
            key=tuple(t[k] for k in ("window","scenario","entry","rule","sample"))
            if name=="orders":
                txs[key].append(t)
            else:
                m.check(t["day"] not in daily[key],"Duplicate date")
                daily[key][t["day"]]=float(t["net"])
    groups={}
    checked=0
    for w,days in WINDOWS.items():
        groups[w]={}
        for sc in SC:
            stats=info["periods"][w]["scenarios"][sc]["arms"]
            pnl={rule:np.array(list(daily[w,sc,"broad3",rule,"standard"].values())) for rule in r.POLICIES}
            ci=s.bootstrap(pnl["learned"],pnl["hour"])
            ci["vs_hour"]=ci.pop("vs_price")
            ci["vs_five"]=s.bootstrap(pnl["learned"],pnl["five"])["vs_price"]
            distribution=Counter(int(t["age"]) for t in txs[w,sc,"broad3","learned","standard"] if t["filled"]=="True")
            groups[w][sc]=dict(bounds=ci,ages=distribution)
            for entry,rule in ARMS:
                rec=stats[entry+"_"+rule]
                full=daily[w,sc,entry,rule,"standard"]
                m.check(sorted(full,key=full.get,reverse=True)[:3]==rec["omitted"],"Wrong omitted dates")
                for tag,skip in (("standard",[]),("ex3",rec["omitted"]),("without_oct10",[OUTLIER])):
                    if tag=="without_oct10" and OUTLIER not in days:
                        continue
                    key=w,sc,entry,rule,tag
                    net=dict.fromkeys(days,0.)
                    orders=txs.pop(key)
                    cash=10000.
                    expected=[d for d in days if d not in skip and entry in events.get(d,{})]
                    m.check([t["day"] for t in orders]==expected,"Wrong dates")
                    for t in orders:
                        d=t["day"]
                        m.check((int(t["minute"]),m.ASSETS.index(t["asset"]))==events[d][entry] and
                                abs(min(125.,cash*.0125)-float(t["cap"]))<1e-8,"Wrong order")
                        if t["reason"]=="model":
                            age=int(t["age"])
                            m.check(age in (*l.AGES,60) and (rule=="learned" or
                                    age==(5 if rule=="five" else 60)),"Wrong exit")
                        net[d]=float(t["net"])
                        cash+=net[d]
                    obs=daily.pop(key)
                    m.check(tuple(obs)==tuple(days) and len(orders)==rec[tag]["submitted"] and
                            sum(t["filled"]=="True" for t in orders)==rec[tag]["filled"] and
                            abs(sum(net.values())-rec[tag]["net"])<1e-7,"Ledger mismatch")
                    np.testing.assert_allclose(list(net.values()),list(obs.values()),atol=1e-8,rtol=0.)
                    checked+=1
    m.check(not daily and not txs,"Unexpected accounts")
    return checked,groups


def run():
    path=ROOT/"result.json"
    info=a.ready94.load(path)
    m.check(info["code"]==version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad results")
    checked,secondary=accounts(info)
    report=dict(accounts=checked,secondary=secondary,missed=cases(),
                source=m.digest(path),code=m.digest(m.BASE/"audit134.py"))
    m.atomic(ROOT/"audit.json",json.dumps(report,indent=2))
    print(checked,secondary["combined"],report["missed"])


if __name__=="__main__":
    m.lower_priority()
    run()
