"""Audit 153 without the eligibility-mask implementation. Independently reprice each order."""
from collections import defaultdict
import json
import numpy as np
import score153 as q
from score153 import m,s,u,e,TEST,ARMS,CLOCK,ROOT,LOAD,z


def proposals(arm,x,events):
    if arm=="mechanical":
        if 200 in events:
            yield events[200]
        return
    first,worst=events.get(ARMS[arm],(1440,-1))
    for j in np.flatnonzero(np.any(x>0,axis=1)):
        t=int(CLOCK[j])
        if arm!="original" and t<first:
            continue
        if arm=="bitcoin":
            k=0
        elif arm=="worst":
            k=worst
        else:
            k=max(range(8),key=lambda col:x[j,col])
        yield t,k
        if arm=="once":
            break


def run():
    result=LOAD(ROOT/"result.json")
    m.check(result["code"]==q.version() and all(m.digest(ROOT/k)==v for k,v in result["files"].items()),
            "Result changed")
    events=q.read()
    m.check(q.h.schedule()==events,"Changed dates")
    _,scores=z.adjusted()
    orders=defaultdict(list)
    for r in z.read(ROOT,"orders.csv"):
        orders[r["cost"],r["arm"],r["kind"],r["day"]].append(r)
    daily={(r["cost"],r["arm"],r["kind"],r["day"]):float(r["net"]) for r in z.read(ROOT,"daily.csv")}
    files=s.tape.manifest()
    modes={(sc,arm,kind):dict(cash=10000.,peak=10000.,dd=0.,halt="",count=0,filled=0)
           for sc in q.COSTS for arm in ARMS for kind in ("full","ex3")
           if sc!="combined_stress" or arm=="gated"}
    firsts={}
    n=0
    for i,day in enumerate(TEST):
        cache={}
        offers={arm:list(proposals(arm,scores[i,:,:,0],events[day])) for arm in ARMS}
        for key,state in modes.items():
            sc,arm,kind=key
            summary=result["groups"][sc][arm][kind]
            entries=iter(orders.pop((*key,day),[]))
            before=state["cash"]
            if not state["halt"] and day not in summary["omitted"]:
                earliest=0
                for t,k in offers[arm]:
                    if t<earliest:
                        continue
                    asset=m.ASSETS[k]
                    r=next(entries)
                    m.check((r["asset"],int(r["minute"]))==(asset,t),"Wrong choice")
                    cap=min(500.,state["cash"]/20)
                    e.match(float(r["budget"]),cap)
                    if k not in cache:
                        cache[k]=s.tape.read(day,asset,files)
                    market=cache[k]
                    tx=e.z.price(market,t,cap,e.RULES[sc])
                    s.audit.verify(market,cap,e.RULES[sc],"hour",(day,t,asset),{},None,tx)
                    m.check(int(r["filled"])==int(bool(tx)),"Incorrect fill flag")
                    e.match(float(r["net"]),tx.net if tx else 0.)
                    state["count"]+=1
                    n+=1
                    if tx is None:
                        continue
                    if key==("normal","gated","full"):
                        firsts.setdefault(day,(tx.buy_first-60_000_000*events[day][200][0])/1e6)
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
            m.check(next(entries,None) is None,"Extra order")
            e.match(state["cash"]-before,daily[(*key,day)])
    m.check(not orders and len(daily)==len(TEST)*len(modes),"Incomplete audit")
    for (sc,arm,kind),state in modes.items():
        stats=result["groups"][sc][arm][kind]
        if kind=="ex3":
            best=sorted(TEST,key=lambda day:daily[sc,arm,"full",day],reverse=True)[:3]
            m.check(best==stats["omitted"],"Wrong exclusions")
        e.match(stats["net"],state["cash"]-10000)
        e.match(stats["drawdown_pct"],state["dd"]*100)
        m.check((stats["halt"],stats["submitted"],stats["filled"])==
                (state["halt"],state["count"],state["filled"]),"Ledger disagreement")
    clocks=result["overlap"]["first_fill_seconds"]
    m.check(set(firsts)==set(clocks),"Missing first fill")
    for day,lag in firsts.items():
        e.match(lag,clocks[day])
    info=dict(code=m.digest(m.BASE/"audit153.py"),source=m.digest(ROOT/"result.json"),accounts=len(modes),
              orders=n,days=len(TEST),median_seconds=float(np.median(list(firsts.values()))))
    m.atomic(ROOT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    m.lower_priority()
    run()
