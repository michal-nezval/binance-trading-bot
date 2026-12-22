"""Independently reconstruct the gate and check all sequential outcomes from the transaction tape."""
from collections import defaultdict
import math
import json
import numpy as np
import score152 as z
from score152 import g,s,u,e,TEST,ARMS,m,LOAD,CLOCK,ROOT


def check_guards():
    source=LOAD(ROOT/"guard.json")
    records=z.read(ROOT,"calibration.csv")
    net,_=u.labels()
    x=u.predictors()
    adjusted=s.read()
    count=0
    for fold in u.FOLDS:
        a,b=fold.calibration,fold.test
        clocks=u.DAYS[a]
        m.check(len(clocks)==45 and m.stamp(clocks[-1])+2*86400000==m.stamp(fold.start)
            and clocks[0]>u.DAYS[fold.fit.stop-1],"Calibration period overlaps")
        scores=g.predict(fold,x[a],LOAD(s.ROOT/"fit.json")["folds"][fold.start])
        for col,arm in enumerate(ARMS):
            daily=defaultdict(list)
            events={(r["day"],int(r["minute"])):r for r in records if r["start"]==fold.start and r["arm"]==arm}
            for i,day in enumerate(clocks):
                for j,t in enumerate(CLOCK):
                    k=int(np.argmax(scores[i,j,:,col]))
                    amount=scores[i,j,k,col]
                    if amount<=0:
                        continue
                    rec=events.pop((day,t))
                    outcome=float(net[a.start+i,j,k])
                    m.check(rec["asset"]==m.ASSETS[k],"Changed calibration winner")
                    e.match(float(rec["forecast"]),amount)
                    e.match(float(rec["net"]),outcome)
                    daily[day].append(amount-outcome)
                    count+=1
            expected=source["guards"][fold.start][arm]
            m.check(not events and len(daily)==expected["active"],"Wrong support")
            means=sorted(math.fsum(v)/len(v) for v in daily.values())
            block=adjusted[b.start-u.START:b.stop-u.START,...,col]
            if len(means)>=3:
                charge=max(0.,math.fsum(means[1:])/(len(means)-1))
                e.match(charge,expected["penalty"])
                block-=expected["penalty"]
            else:
                m.check(expected["penalty"] is None,"Insufficient support")
                block[:]=0
    m.check(len(records)==count,"Missing calibration dates")
    np.testing.assert_array_equal(adjusted,z.adjusted()[1])
    return adjusted,count


def verify(pred,res):
    grouped=defaultdict(list)
    for r in z.read(ROOT,"orders.csv"):
        grouped[r["cost"],r["arm"],r["kind"],r["day"]].append(r)
    daily={(r["cost"],r["arm"],r["kind"],r["day"]):float(r["net"]) for r in z.read(ROOT,"daily.csv")}
    files=s.tape.manifest()
    modes={(sc,arm,kind):dict(cash=10000.,peak=10000.,dd=0.,halt="",count=0,filled=0)
           for sc in s.COSTS for arm in ARMS for kind in ("full","ex3")}
    n=0
    for i,day in enumerate(TEST):
        cache={}
        for key,state in modes.items():
            sc,arm,kind=key
            summary=res["groups"][sc][arm][kind]
            orders=iter(grouped.pop((*key,day),[]))
            before=state["cash"]
            if not state["halt"] and day not in summary["omitted"]:
                col=ARMS.index(arm)
                earliest=0
                for j in np.flatnonzero((pred[i,:,:,col]>0).any(1)):
                    t=int(CLOCK[j])
                    if t<earliest:
                        continue
                    k=max(range(8),key=lambda q:pred[i,j,q,col])
                    asset=m.ASSETS[k]
                    r=next(orders)
                    m.check((r["asset"],int(r["minute"]))==(asset,t),"Wrong choice")
                    cap=min(500.,state["cash"]/20)
                    e.match(float(r["budget"]),cap)
                    e.match(float(r["score"]),pred[i,j,k,col])
                    if k not in cache:
                        cache[k]=s.tape.read(day,asset,files)
                    market=cache[k]
                    tx=e.z.price(market,t,cap,e.RULES[sc])
                    s.audit.verify(market,cap,e.RULES[sc],"hour",(day,t,asset),{},None,tx)
                    m.check(r["filled"]==str(bool(tx)),"Incorrect fill flag")
                    e.match(float(r["net"]),tx.net if tx else 0.)
                    state["count"]+=1
                    n+=1
                    if tx is None:
                        continue
                    state["filled"]+=1
                    for v in tx.marks:
                        equity=state["cash"]+v
                        state["peak"]=max(equity,state["peak"])
                        state["dd"]=max(state["dd"],1-equity/state["peak"])
                    state["cash"]+=tx.net
                    earliest=tx.last+1
                    if tx.left or state["dd"]>=.02:
                        state["halt"]=("inventory" if tx.left else "drawdown")+" "+day
                        break
            m.check(next(orders,None) is None,"Extra order")
            e.match(state["cash"]-before,daily[(*key,day)])
    m.check(not grouped and len(daily)==len(TEST)*len(modes),"Incomplete audit")
    for (sc,arm,kind),state in modes.items():
        stats=res["groups"][sc][arm][kind]
        if kind=="ex3":
            best=sorted(TEST,key=lambda day:daily[sc,arm,"full",day],reverse=True)[:3]
            m.check(best==stats["omitted"],"Wrong exclusions")
        e.match(stats["net"],state["cash"]-10000)
        e.match(stats["drawdown_pct"],state["dd"]*100)
        m.check((stats["halt"],stats["submitted"],stats["filled"])==
                (state["halt"],state["count"],state["filled"]),"Ledger disagreement")
    return n


def run():
    res=LOAD(ROOT/"result.json")
    m.check(res["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in res["files"].items()),"Run drift")
    pred,cal=check_guards()
    info=dict(code=m.digest(m.BASE/"audit152.py"),source=m.digest(ROOT/"result.json"),
              maxima=cal,orders=verify(pred,res))
    m.atomic(ROOT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    m.lower_priority()
    run()
