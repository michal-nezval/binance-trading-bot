"""Verify event clocks, matched four-hour returns and individual account settlements."""
import csv
import json
import numpy as np

import simulate100 as s
import audit99
from simulate100 import b,a,m,tape,o,ROOT,DAYS
from audit99 import match,take


def event_study():
    """Compare gross drift before the stop and size constraints. Never filter the simulation."""
    data=b.bars()
    scores=b.load()
    events=[]
    idx=m.DAYS.index(DAYS[0])*288
    with (ROOT/"matched.csv").open(newline="") as src:
        original=list(csv.DictReader(src))
    for r in original:
        j=DAYS.index(r["day"])
        slot=int(r["minute"])//5
        end=idx+j*288+slot
        k=m.ASSETS.index(r["asset"])
        history=data[end-289:end-1,k]
        high,price,turnover=data[end-1,k]
        m.check(price>history[:,0].max() and turnover>=12500,"False breakout")
        match(r["multiple"],turnover/history[:,2].mean())
        for u in range(end-13,end-1):
            prev=data[u-288:u,k]
            m.check(data[u,k,2]<12500 or data[u,k,1]<=prev[:,0].max() or prev[:,2].sum()==0,
                    "Repeated breakout")
        if float(r["multiple"])<b.SPEC["multiple"]:
            continue
        m.check(scores["volume"][j,slot].argmax()==k and scores["volume"][j,slot,k]>0,
                "Volume leader mismatch")
        future=data[end+b.HORIZON-1,:,1]
        entry=data[end-1,:,1]
        move=(future/entry-1)*10000
        others=np.arange(b.W)!=k
        events.append((j,move[k],move[others].mean(),float(r["selected"]),float(r["peer_mean"])))
    m.check(len(events)==int((scores["volume"].max(2)>0).sum()),"Unverified signals")
    day,move,basket,net,peer=np.array(events).T
    weights=np.bincount(day.astype(int),minlength=len(DAYS))
    def interval(x):
        rng=np.random.default_rng(100)
        total=np.bincount(day.astype(int),weights=x,minlength=len(DAYS))
        n=len(DAYS)
        starts=rng.integers(0,n,(5000,(n+27)//28))
        sample=(starts[:,:,None]+np.arange(28)).reshape(5000,-1)[:,:n]%n
        ratio=total[sample].sum(1)/weights[sample].sum(1)
        return dict(mean=float(x.mean()),low=float(np.quantile(ratio,.025)),high=float(np.quantile(ratio,.975)))
    return dict(n=len(events),days=int((weights>0).sum()),gross_close_bp=interval(move),
                peer_close_bp=interval(basket),gross_difference_bp=interval(move-basket),
                net_usdc=interval(net),net_difference_usdc=interval(net-peer))


def verify_trade(market,scenario,minute,cap,tx):
    latency,share,slip=o.f.PLAN["scenarios"][scenario]
    fee=o.f.PLAN["fee"]
    first=minute+latency
    factor=(1+slip)*(1+fee)
    cost,qty,_=take(market.buy,first,first+1,cap/factor,share)
    if not qty:
        m.check(tx is None,"Filled order without volume")
        return 0.,-1
    m.check(tx is not None,"Absent fill")
    when=minute+b.SPEC["hold"]
    for i in range(first,when):
        if market.close[i]<=cost/qty*(1-o.f.PLAN["stop"]):
            when=i+1
            break
    sold,received,last=take(market.sell,when+latency,1440,qty,share)
    left=qty-sold
    if left>qty*1e-12:
        last=1439
    charge=(cost*(1+slip)+received*(1-slip))*fee
    friction=slip*(cost+received)
    net=received-cost-charge-friction
    for k,v in dict(first=first,trigger=when,sale=when+latency,last=last,budget=cap,qty=qty,
                    paid=cost*factor,gross=received-cost,fees=charge,slip=friction,net=net,left=left).items():
        match(tx[k],v)
    return net,last


def verify():
    report=a.ready94.load(ROOT/"result.json")
    m.check(a.ready94.load(ROOT/"status.json")["stage"]=="done" and report["code"]==s.version(),
            "Incomplete replay")
    records=tape.manifest()
    scores=b.load()
    tables=audit99.records(ROOT,report["files"])
    m.check(m.digest(ROOT/"orders.csv")==report["files"]["orders"],"Changed orders")
    orders={}
    with (ROOT/"orders.csv").open(newline="") as src:
        for row in csv.DictReader(src):
            key=tuple(row[k] for k in ("arm","scenario","variant","day"))
            orders.setdefault(key,[]).append(row)
    states={}
    for k,scenario in s.KEYS:
        group=report["scenarios"][scenario]["arms"][k]
        for v in ("standard","ex3","diagnostic"):
            states[k,scenario,v]=dict(cash=s.q.INITIAL,count=0,submitted=0,summary=group[v],
                omit=group["removed"] if v=="ex3" else [],daily={})
    for j,day in enumerate(DAYS):
        cache={}
        for key,state in states.items():
            arm,scenario,variant=key
            entry=tables["days"][key].popleft()
            m.check(entry["day"]==day,"Skipped day")
            opening=state["cash"]
            halt=state["summary"]["halt"]
            until=halt.split()[-1] if halt else None
            active=day not in state["omit"] and (until is None or day<=until)
            rows=orders.pop((*key,day),[])
            index=0
            locked=-1
            if active:
                for t in np.flatnonzero(scores[arm][j].max(1)>0):
                    minute=int(t)*5
                    if minute<=locked:
                        continue
                    if index==len(rows):
                        m.check(until==day,"Skipped order")
                        break
                    row=rows[index]
                    index+=1
                    k=scores[arm][j,t].argmax()
                    asset=m.ASSETS[k]
                    m.check((row["asset"],int(row["minute"]))==(asset,minute),"Wrong winner or time")
                    match(row["ratio"],scores[arm][j,t,k])
                    cap=min(o.f.TICKET,state["cash"]*o.f.PLAN["limit"])
                    match(row["budget"],cap)
                    tx=tables["trades"][key].popleft() if row["filled"]=="True" else None
                    if tx:
                        m.check((tx["day"],tx["asset"],int(tx["minute"]))==(day,asset,minute),"Wrong trade")
                        state["count"]+=1
                    if asset not in cache:
                        cache[asset]=tape.read(day,asset,records)
                    pnl,locked=verify_trade(cache[asset],scenario,minute,cap,tx)
                    match(pnl,row["net"])
                    state["cash"]+=pnl
                    state["submitted"]+=1
            match(state["cash"]-opening,entry["net"])
            state["daily"][day]=float(entry["net"])
            m.check(index==len(rows),"Extra order")
    for key,state in states.items():
        stats=state["summary"]
        match(stats["net"],state["cash"]-s.q.INITIAL)
        m.check(stats["submitted"]==state["submitted"] and stats["filled"]==state["count"],
                "Trade counts differ")
        if key[-1]=="ex3":
            actual=states[key[0],key[1],"standard"]["daily"]
            m.check(state["omit"]==sorted(actual,key=actual.get,reverse=True)[:3],"Invalid exclusions")
    m.check(not orders and all(not any(items.values()) for items in tables.values()),"Surplus entries")
    return dict(accounts=len(states),submitted=sum(r["submitted"] for r in states.values()),
                trades=sum(r["count"] for r in states.values()),result=m.digest(ROOT/"result.json"))


if __name__=="__main__":
    m.lower_priority()
    results=verify()
    results.update(events=event_study(),script=m.digest(m.BASE/"audit100.py"),helpers=m.digest(m.BASE/"audit99.py"))
    m.atomic(ROOT/"audit.json",json.dumps(results,indent=2,allow_nan=False))
    print(results)
