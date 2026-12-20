"""Chronological execution with a risk check at the close of every minute."""
from pathlib import Path
import json
import numpy as np
from source81 import OUT,SPEC,PRIOR,signals,pairs,ARMS
from bench80 import (DATES,ASSETS,TICKET,PLAN,Account,TRADE,SUMMARY,read,save_csv,check,compare,lower_priority,
                     stamp,utc,digest,atomic,minute,intervals,rates)
from stop79 import exit_at
from sequence67 import MIN,consume
from tape71 import tape,bars


def inventory(scores):
    meta = json.loads((OUT/"sources.json").read_text())
    check(meta["spec"]==SPEC and meta["archives"]==digest(OUT/"archives.csv"),"Stale archives")
    check(meta["code"]==digest(Path("source81.py")) and meta["fetcher"]==digest(Path("source71.py")),"Stale code")
    rows = read("archives.csv",OUT)
    check([(r["day"],r["asset"]) for r in rows]==pairs(scores),"Missing proposals")
    return rows


def compress(x,slots):
    # Keep every sell from the first proposal. A minute risk stop could use any of them.
    _,qty,quote,t,sell = x.T
    needed = [int(i)*15+delay for i in slots for delay,_,_ in PLAN["scenarios"].values()]
    buys = (sell==0)&np.isin(t.astype(np.int64)//MIN,needed)
    sales = (sell==1)&(t>=min(needed)*MIN)
    return tuple(tuple(col[mask] for col in (t,qty,quote)) for mask in (buys,sales))


def build(scores):
    cache,facts = {},[]
    slots = {}
    for arr in scores.values():
        for d,i,a in np.argwhere(arr>0):
            slots.setdefault((int(DATES[d]),int(a)),set()).add(int(i))
    for n,r in enumerate(inventory(scores),1):
        key = stamp(r["day"]),ASSETS.index(r["asset"])
        _,raw = bars(r["asset"],r["day"])
        x = tape(r,raw)
        cache[key] = raw[:,3].copy(),compress(x,slots[key])
        facts.append([r["day"],r["asset"],len(slots[key]),len(x)])
        del x
        if n%20==0:
            print(n,sum(r[-1] for r in facts),flush=True)
    save_csv(OUT/"coverage.csv","day asset slots prints",facts)
    return cache


def execute(info,i,budget,scenario):
    close,(buys,sells) = info
    delay,share,buy,sell = rates(scenario)
    first = i*15+delay
    entry = consume(buys,first,first+1,budget/buy,share,True)
    if entry is None:
        return None
    spent,qty,begin,done = entry
    paid = min(spent*buy,budget)
    price = spent/qty
    when,reason = exit_at(close,i,first,price)
    sale = when+delay
    left,received = qty,0.
    path = list(qty*close[first:sale]*sell-paid)
    open_sale = end_sale = None
    for j in range(sale,1440):
        leg = consume(sells,j,j+1,left,share,False)
        if leg is not None:
            quantity,value,start,end_sale = leg
            if open_sale is None:
                open_sale = start
            left -= quantity
            received += value
        path.append((received+left*close[j])*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    path[-1] = received*sell-paid
    check(first<=begin//MIN<=done//MIN<when<sale<=j,"Invalid timing")
    return (first,j,reason,paid,qty,left,received,path[-1],path),(price,begin,done,sale,open_sale,end_sale)


def simulate(p,cache,s,excluded=()):
    a = Account("USDC",s,excluded)
    a.details = []
    for d,day in enumerate(DATES):
        day = int(day)
        def place(_,asset,i,budget,scenario,mark):
            result = execute(cache[day,asset],i,budget,scenario)
            if result is None:
                return None
            a.details.append(result[1])
            return result[0]
        a.day(day,p[d],None,order=place)
    return a


def main():
    lower_priority()
    scores = signals()
    cache = build(scores)
    matched,ledger,orders,summary,stats = [],[],[],[],[]
    for r in read("trades.csv",PRIOR):
        if r["quote"]!="USDC":
            continue
        day,a = stamp(r["decision"][:10]),ASSETS.index(r["asset"])
        result = execute(cache[day,a],minute(r["decision"])//15,float(r["budget"]),r["scenario"])
        check(result is not None,"Lost matched entry")
        trade,_ = result
        compare(trade[3],r["cost"])
        matched.append([r["arm"],r["scenario"],r["decision"],r["asset"],r["reason"],trade[2],
                        r["net"],trade[7],trade[7]-float(r["net"])])
    old = read("days.csv",PRIOR)
    for arm,p in scores.items():
        for s in PLAN["scenarios"]:
            a = simulate(p,cache,s)
            reduced = simulate(p,cache,s,sorted(a.days,key=a.days.get,reverse=True)[:3])
            summary.append([arm,*a.summary(reduced)])
            print(*summary[-1],flush=True)
            orders.extend([arm,*r,*detail] for r,detail in zip(a.trades,a.details,strict=True))
            ledger.extend([arm,s,utc(d)[:10],v,reduced.days[d]] for d,v in a.days.items())
            prev = [r for r in old if (r["arm"],r["quote"],r["scenario"])==(arm,"USDC",s)]
            np.testing.assert_array_equal([stamp(r["day"]) for r in prev],DATES)
            net = np.array(list(a.days.values()))
            delta = net-np.array([float(r["net"]) for r in prev])
            _,ci,n = intervals(np.column_stack((np.ones(len(net)),net,delta)))
            for j,(label,v) in enumerate((("net",net),("difference",delta))):
                stats.append([arm,s,label,v.sum(),*(len(net)*ci[:,j]),n])
    save_csv(OUT/"fixed.csv","arm scenario decision asset before after net80 net81 change",matched)
    save_csv(OUT/"days.csv","arm scenario day net replay_ex3",ledger)
    save_csv(OUT/"simulation.csv","arm "+SUMMARY,summary)
    save_csv(OUT/"trades.csv","arm "+TRADE+" entry_px buy_first_us buy_last_us sale_minute sell_first_us sell_last_us",orders)
    save_csv(OUT/"intervals.csv","arm scenario metric total lo hi draws",stats)
    passed = all(row[-1] for row in summary if row[0]=="joint") and all(
             r[4]>0 for r in stats if r[:3]==["joint","normal","net"])
    paths = ["prints81.py","margin80.py","tape71.py","sequence67.py","stop79.py","replay40.py"]
    files = ("simulation.csv","days.csv","fixed.csv","trades.csv","intervals.csv","coverage.csv","sources.json")
    atomic(OUT/"result.json",json.dumps(dict(usdc_stage=bool(passed),sources={p:digest(Path(p)) for p in paths},
           files={f:digest(OUT/f) for f in files}),indent=2))


if __name__=="__main__":
    main()
