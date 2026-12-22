"""Audit serialized ledgers and separate the growth of budgets from realized profits."""
import csv
from collections import defaultdict
import json
import numpy as np
from scale135 import ROOT,m,a,z,prior,version,fail,ARMS,SIZES,RULES


def rows(name):
    with (ROOT/name).open(newline="") as src:
        yield from csv.DictReader(src)


def audit(info):
    daily=defaultdict(dict)
    orders=defaultdict(list)
    for name in ("orders.csv","daily.csv"):
        for t in rows(name):
            key=tuple(t[k] for k in ("window","arm","size","scenario","sample"))
            if name=="orders.csv":
                orders[key].append(t)
            else:
                m.check(t["day"] not in daily[key],"Duplicate date")
                daily[key][t["day"]]=float(t["net"])
    count=trades=0
    effects={}
    signals=prior.r.schedule()
    for w,days in prior.WINDOWS.items():
        effects[w]={}
        for sc in RULES:
            effects[w][sc]={}
            for arm in ARMS:
                small=orders[w,arm,"125",sc,"standard"]
                for size in SIZES:
                    key=w,arm,str(size),sc
                    variants=info["groups"][w][sc]["arms"][arm][str(size)]
                    full=daily[(*key,"standard")]
                    m.check(variants["ex3"]["omitted"]==sorted(full,key=full.get,reverse=True)[:3],"Exclusions mismatch")
                    for tag,rec in variants.items():
                        k=(*key,tag)
                        omit=rec["omitted"]
                        obs=orders.pop(k)
                        dnet=daily.pop(k)
                        start=10000.
                        expected=dict.fromkeys(days,0.)
                        allowed=[d for d in days if d not in omit and "broad3" in signals.get(d,{}) and
                                 (not rec["halt"] or d<=rec["halt"].split()[-1])]
                        m.check([t["day"] for t in obs]==allowed,"Wrong schedule")
                        for t in obs:
                            day=t["day"]
                            m.check((int(t["minute"]),m.ASSETS.index(t["asset"]))==signals[day]["broad3"],"Wrong order")
                            cap=float(t["cap"])
                            paid=float(t["paid"])
                            net=float(t["net"])
                            m.check(0<=paid<=cap and abs(cap-min(size,start*size/10000))<1e-8,"Wrong capital")
                            m.check(abs(net-float(t["gross"])+float(t["fees"])+float(t["slip"]))<1e-7,"Costs")
                            if paid:
                                age=int(t["age"])
                                m.check(t["filled"]=="True" and (t["reason"]=="risk" or
                                    (arm=="learned" and age in (*prior.l.AGES,60)) or
                                    (arm=="hour" and age==60) or (arm=="ten" and age==10)),"Invalid sale")
                                trades+=1
                            expected[day]=net
                            start+=net
                        m.check(tuple(dnet)==tuple(days) and abs(start-10000-rec["net"])<1e-7 and
                                len(obs)==rec["submitted"] and sum(t["filled"]=="True" for t in obs)==rec["filled"],
                                "Accounting mismatch")
                        np.testing.assert_allclose(list(dnet.values()),list(expected.values()),atol=1e-8,rtol=0.)
                        count+=1
                        if tag=="standard" and arm=="learned":
                            m.check([t["day"] for t in small]==allowed,"Incomparable account halt")
                            diffs=[float(t["net"])-float(v["net"])*size/125 for t,v in zip(obs,small,strict=True)]
                            effects[w][sc][size]=dict(gap=sum(diffs),changed=sum(t["age"]!=v["age"]
                                for t,v in zip(obs,small,strict=True)),worst=allowed[int(np.argmin(diffs))])
    m.check(not orders and not daily and trades==info["checked"],"Incomplete reconciliation")
    return count,effects


def run():
    path=ROOT/"result.json"
    info=a.ready94.load(path)
    m.check(info["code"]==version() and info["errors"]==fail(info["groups"]) and
           all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad results")
    count,effects=audit(info)
    report=dict(accounts=count,effects=effects,source=m.digest(path),code=m.digest(m.BASE/"audit135.py"))
    m.atomic(ROOT/"audit.json",json.dumps(report,indent=2))
    print(count,effects["combined"]["normal"])


if __name__=="__main__":
    m.lower_priority()
    run()
