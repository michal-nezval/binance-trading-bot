"""Reproduce the sequence of transfer orders and mark all legs together by UTC minute."""
from collections import defaultdict
import math
import json
import numpy as np
import basket154 as b
from basket154 import m,s,q,e,z,ROOT,TEST,CLOCK,LOAD


def run():
    result=LOAD(ROOT/"result.json")
    m.check(result["code"]==b.version() and all(m.digest(ROOT/k)==v for k,v in result["files"].items()),
            "Result changed")
    assets,days,records=b.read()
    books,n=b.books(assets,days,records)
    m.check(n==result["prints"],"Tape changed")
    events=q.read()
    _,adjusted=z.adjusted()
    grouped=defaultdict(list)
    for r in z.read(ROOT,"orders.csv"):
        grouped[r["cost"],r["arm"],r["kind"],r["day"]].append(r)
    daily={(r["cost"],r["arm"],r["kind"],r["day"]):float(r["net"]) for r in z.read(ROOT,"daily.csv")}
    paths=orders=0
    for sc,arms in result["groups"].items():
        for arm,runs in arms.items():
            members=assets if arm in (b.MAIN,b.CONTROL) else [arm]
            for kind,stats in runs.items():
                paths+=1
                omitted=[] if kind=="full" else sorted(TEST,key=lambda d:daily[sc,arm,"full",d],reverse=True)[:3]
                m.check(stats["omitted"]==omitted,"Exclusions")
                peak=cash=10000.
                dd=0.
                halt=""
                filled=batches=attempts=0
                paid=0.
                for i,day in enumerate(TEST):
                    before=cash
                    items=iter(grouped.pop((sc,arm,kind,day),[]))
                    after=0
                    if 200 in events[day] and day not in omitted and not halt:
                        start=events[day][200][0]
                        for j,minute in enumerate(CLOCK):
                            t=int(minute)
                            if t<start or t<after:
                                continue
                            if arm==b.CONTROL:
                                if t!=start:
                                    continue
                            elif not np.any(adjusted[i,j,:,0]>0):
                                continue
                            budget=min(500.,cash/20)/len(members)
                            legs=[]
                            for asset in members:
                                attempts+=1
                                orders+=1
                                row=next(items)
                                m.check((int(row["minute"]),row["asset"])==(t,asset),"Choice mismatch")
                                e.match(float(row["budget"]),budget)
                                market=books[day,asset]
                                tx=e.z.price(market,t,budget,e.RULES[sc])
                                s.audit.verify(market,budget,e.RULES[sc],"hour",(day,t,asset),{},None,tx)
                                m.check(int(row["filled"])==int(bool(tx)),"Missing fill")
                                e.match(float(row["net"]),tx.net if tx else 0.)
                                if tx:
                                    filled+=1
                                    paid+=tx.paid
                                    legs.append(tx)
                            if not legs:
                                continue
                            batches+=1
                            after=max(tx.last for tx in legs)+1
                            for slot in range(min(tx.first for tx in legs),after):
                                value=cash+math.fsum(tx.marks[slot-tx.first] if slot<=tx.last else tx.net for tx in legs)
                                peak=max(peak,value)
                                dd=max(dd,1-value/peak)
                            cash+=math.fsum(tx.net for tx in legs)
                            residual=any(tx.left for tx in legs)
                            if residual or dd>=.02:
                                halt=("inventory" if residual else "drawdown")+" "+day
                                break
                    m.check(next(items,None) is None,"Unexpected order")
                    e.match(cash-before,daily[sc,arm,kind,day])
                for name,v in (("drawdown_pct",100*dd),("net",cash-10000),("paid",paid)):
                    e.match(stats[name],v)
                m.check((attempts,filled,batches,halt)==(stats["submitted"],stats["filled"],stats["batches"],
                                                       stats["halt"]),"Portfolio mismatch")
    m.check(not grouped and len(daily)==paths*len(TEST) and paths==32,"Unaccounted paths")
    data=dict(code=m.digest(m.BASE/"audit154.py"),source=m.digest(ROOT/"result.json"),orders=orders,
              paths=paths,prints=n)
    m.atomic(ROOT/"audit.json",json.dumps(data,indent=2))
    print(data)


if __name__=="__main__":
    m.lower_priority()
    run()
