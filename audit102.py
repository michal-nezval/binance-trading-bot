"""Verify shifted clocks by replaying the chosen minute and one print at a time."""
import json
import numpy as np

import audit99
import replay102 as r
from replay102 import c,ROOT,DAYS,m,o,a,tape


def settlement(market,minute,cap,scenario):
    latency,share,slip=o.f.PLAN["scenarios"][scenario]
    fee=o.f.PLAN["fee"]
    factor=(1+slip)*(1+fee)
    first=minute+latency
    spent,qty,_=audit99.take(market.buy,first,first+1,cap/factor,share)
    if not qty:
        return None
    end=o.f.END
    marks=[]
    trigger=end
    for when in range(first+1,end+1):
        price=market.close[when-1]
        if price<=spent/qty*(1-o.f.PLAN["stop"]):
            trigger=when
            break
        if (when-minute)%15==0:
            marks.append(price)
            if len(marks)>=3 and marks[-3]>marks[-2]>marks[-1]:
                trigger=when
                break
    sold,value,last=audit99.take(market.sell,trigger+latency,1440,qty,share)
    left=qty-sold
    if left>qty*1e-12:
        last=1439
    charges=(spent*(1+slip)+value*(1-slip))*fee
    spread=slip*(spent+value)
    return dict(first=first,trigger=trigger,sale=trigger+latency,last=last,budget=cap,qty=qty,
                paid=spent*factor,gross=value-spent,fees=charges,slip=spread,
                net=value-spent-charges-spread,left=left)


def run():
    info=a.ready94.load(ROOT/"result.json")
    m.check(info["code"]==r.version(),"Changed simulation")
    verified=a.ready94.load(ROOT/"verified.json")
    m.check(verified["source"]==c.sources() and verified["digest"]==m.digest(ROOT/"scores.npz"),
            "Changed scores")
    tables=audit99.records(ROOT,info["files"])
    m.check(info["files"]["orders"]==m.digest(ROOT/"orders.csv"),"Changed orders")
    records=tape.manifest()
    with np.load(ROOT/"scores.npz",allow_pickle=False) as src:
        raw=src["values"]
    states={}
    for k,sc in r.KEYS:
        group=info["scenarios"][sc]["arms"][k]
        for variant in ("standard","ex3"):
            states[k,sc,variant]=dict(cash=r.q.INITIAL,orders=0,fills=0,daily={},
                summary=group[variant],omit=group["removed"] if variant=="ex3" else [])
    for j,day in enumerate(DAYS):
        cache={}
        proposals=np.flatnonzero(raw[j].max(1)>30)
        for key,state in states.items():
            arm,scenario,variant=key
            start=state["cash"]
            date=tables["days"][key].popleft()
            m.check(date["day"]==day,"Wrong account date")
            locked=-1
            m.check(not state["summary"]["halt"],"Review halted simulation separately")
            if day not in state["omit"]:
                for t in proposals:
                    minute=int(t)*5
                    if minute<=locked or (arm!="five" and minute%15!={"quarter":0,"offset5":5,"offset10":10}[arm]):
                        continue
                    k=int(raw[j,t].argmax())
                    cap=min(o.f.TICKET,state["cash"]*o.f.PLAN["limit"])
                    if k not in cache:
                        cache[k]=tape.read(day,m.ASSETS[k],records)
                    result=settlement(cache[k],minute,cap,scenario)
                    state["orders"]+=1
                    if result is None:
                        continue
                    tx=tables["trades"][key].popleft()
                    m.check((tx["day"],int(tx["minute"]),tx["asset"])==(day,minute,m.ASSETS[k]),
                            "Wrong order")
                    for field,value in result.items():
                        audit99.match(tx[field],value)
                    locked=result["last"]
                    state["cash"]+=result["net"]
                    state["fills"]+=1
            audit99.match(state["cash"]-start,date["net"])
            state["daily"][day]=float(date["net"])
    for key,state in states.items():
        stats=state["summary"]
        audit99.match(stats["net"],state["cash"]-r.q.INITIAL)
        m.check(stats["submitted"]==state["orders"] and stats["filled"]==state["fills"],"Wrong orders")
        if key[-1]=="ex3":
            days=states[key[0],key[1],"standard"]["daily"]
            m.check(sorted(days,key=days.get,reverse=True)[:3]==state["omit"],"Wrong exclusions")
    m.check(all(not any(rows.values()) for rows in tables.values()),"Surplus entries")
    result=dict(accounts=len(states),submitted=sum(r["orders"] for r in states.values()),
                trades=sum(r["fills"] for r in states.values()),result=m.digest(ROOT/"result.json"),
                code=m.digest(m.BASE/"audit102.py"),executor=m.digest(m.BASE/"audit99.py"))
    m.atomic(ROOT/"audit.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    m.lower_priority()
    run()
