"""Recompute all budgets when the highest-return reclaim day is removed."""
import json
from score138 import ROOT,m,a,h,markets,z,RULES,capacity


def run():
    path=ROOT/"result.json"
    m.check(a.ready94.load(ROOT/"audit.json")["source"]==m.digest(path),"Wrong audit")
    report=a.ready94.load(path)
    old=report["periods"]["extended"]["scenarios"]["normal"]["arms"]
    event=old["reclaim"]["ex3"]["omitted"][0]
    groups=h.read()
    books=markets(groups)
    results={}
    for arm in ("shock","reclaim","either"):
        days={}
        for d,g in groups.items():
            v=g.get(arm)
            days[d]=dict(signal=dict(immediate=v[0],asset=m.ASSETS[v[1]]) if v else None)
        def fetch(d,t,cap,sc):
            return z.checked(books[d,groups[d][arm][1]],t,cap,RULES[sc])
        full=z.replay(days,fetch,125,"normal")
        acc=z.replay(days,fetch,125,"normal",(event,))
        m.check(full.summary()["net"]==old[arm]["standard"]["net"],"Full mismatch")
        results[arm]=dict(day=full.daily[event],net=acc.summary()["net"],orders=len(acc.orders))
        for d,t,k,cap,tx in full.ledger:
            if d==event:
                results[arm].update(asset=k,minute=t,buy=tx.price,sell=(tx.net+tx.paid)/tx.qty/
                        ((1-z.FEE)*(1-RULES["normal"].slip)),trigger=tx.trigger,final=tx.last,paid=tx.paid)
    m.atomic(ROOT/"concentration.json",json.dumps(dict(day=event,results=results,source=m.digest(path),
             code=m.digest(m.BASE/"concentration138.py")),indent=2))
    print(event,results)


if __name__=="__main__":
    m.lower_priority()
    run()
