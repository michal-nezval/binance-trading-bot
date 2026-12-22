"""Descriptive post-fill exposure matching. Never used as a decision rule."""
import json
import numpy as np
import audit163 as audit
from audit163 import s,m,e,ROOT,WINDOWS,ARMS


def sizes(rows,target):
    paid=sum(float(r["paid"]) for r in rows)
    m.check(0<=target<=paid,"Impossible match")
    if target==paid:
        return [float(r["cap"]) for r in rows]
    return [float(r["paid"])*target/paid for r in rows]


def run():
    data=s.LOAD(ROOT/"result.json")
    m.check(data["code"]==audit.q.version() and s.LOAD(ROOT/"audit.json")["source"]==m.digest(ROOT/"result.json")
            and data["files"]["fixed.csv"]==m.digest(ROOT/"fixed.csv"),"Source drift")
    picks,market=s.read()
    fixed=audit.read("fixed.csv","cost arm")
    rows=[]
    series={}
    for d in picks:
        for cost in e.RULES:
            source=[fixed[cost,arm][d] for arm in ARMS]
            totals=[sum(float(r["paid"]) for r in legs) for legs in source]
            target=min(totals)
            pair=[]
            for arm,legs,total in zip(ARMS,source,totals,strict=True):
                paid=net=0.
                for row,cap in zip(legs,sizes(legs,target),strict=True):
                    m.check(float(row["left"])==0,"Unsold")
                    if total==target:
                        paid+=float(row["paid"])
                        net+=float(row["net"])
                    elif cap>0:
                        tx=s.trade(market(d,row["asset"]),cap,e.RULES[cost])
                        m.check(tx and not tx.left,"Missing control")
                        paid+=tx.paid
                        net+=tx.net
                e.match(paid,target)
                pair.append(net)
            series[cost,d]=pair
            rows.append((d,cost,*totals,target,*pair,pair[0]-pair[1]))
    m.save_csv(ROOT/"matched.csv","day cost leaders_paid btc_paid common leaders_net btc_net delta",rows)
    summary={}
    for w,days in WINDOWS.items():
        for sc in e.RULES:
            x,y=np.array([series.get((sc,d),(0.,0.)) for d in days]).T
            delta=x-y
            bounds=e.r.perf.bootstrap(x,y)["vs_price"]
            result=dict(leader=float(x.sum()),btc=float(y.sum()),delta=bounds,
                        wins=int((delta>1e-8).sum()),losses=int((delta< -1e-8).sum()),
                        excluding_three_best_deltas=float(np.sort(delta)[:-3].sum()),
                        common=sum(r[4] for r in rows if r[0] in days and r[1]==sc))
            summary[w+"/"+sc]=result
            if sc=="normal" or w=="combined":
                print(w,sc,result,flush=True)
    m.atomic(ROOT/"matched.json",json.dumps(dict(summary=summary,code=m.digest(m.BASE/"matched163.py"),
             source=m.digest(ROOT/"result.json"),sha=m.digest(ROOT/"matched.csv")),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
