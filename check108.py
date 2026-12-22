"""Second implementation. Spend individual prints and verify stop, cash and all marks."""
from bisect import bisect_left
import numpy as np
from audit99 import match
from execution108 import MIN,SEC,FEE,WINDOWS,m,o,q


def take(side,begin,end,cap,share):
    lo=bisect_left(side.times,begin)
    hi=bisect_left(side.times,end)
    used=got=0.
    times=[]
    by_minute={}
    for i in range(lo,hi):
        volume=int(side.amount[i+1]-side.amount[i])
        value=int(side.other[i+1]-side.other[i])
        available=share*volume/100000000
        remaining=cap-used
        size=min(available,remaining)
        times.append(int(side.times[i]))
        # If this print covers the remainder, the order ends here even if
        # used + (cap - used) rounds one ulp below cap.
        used=cap if available>=remaining else used+size
        got+=value/volume*size
        by_minute[times[-1]//MIN]=(used,got)
        if available>=remaining or used>=cap:
            break
    return used,got,times,by_minute


def transaction(market,at,cap,rule):
    # One division by the gross rate is part of the size convention. Dividing twice
    # changes the last bit and can move a close exactly on the stop past the boundary.
    gross_rate=(1+FEE)*(1+rule.slip)
    spent,qty,buys,_=take(market.buy,at*MIN+rule.start*SEC,at*MIN+rule.end*SEC,
                         cap/gross_rate,rule.share)
    if not buys:
        return None
    px=spent/qty
    first=buys[0]//MIN
    m.check(first==buys[-1]//MIN,"Entry crosses stop observation")
    trigger=at+60
    reason="hour"
    for t in range(first,trigger):
        if market.close[t]<=px*(1-o.f.PLAN["stop"]):
            trigger=t+1
            reason="risk"
            break
    sale=trigger+rule.sale
    sold,got,sells,partial=take(market.sell,sale*MIN,1440*MIN,qty,rule.share)
    left=qty-sold if sold<qty*(1-1e-12) else 0.
    last=1439 if left else sells[-1]//MIN
    paid=spent*(1+rule.slip)*(1+FEE)
    fees=FEE*(spent*(1+rule.slip)+got*(1-rule.slip))
    slip=rule.slip*(spent+got)
    net=got-spent-fees-slip
    marks=[]
    used=received=0.
    for i in range(first,last):
        if i in partial:
            used,received=partial[i]
        marks.append(((qty-used)*market.close[i]+received)*(1-rule.slip)*(1-FEE)-paid)
    return dict(first=first,trigger=trigger,sale=sale,last=last,paid=paid,qty=qty,price=px,
                gross=got-spent,fees=fees,slip=slip,net=net,left=left,buy_first=buys[0],buy_last=buys[-1],
                sell_first=sells[0] if sells else -1,sell_last=sells[-1] if sells else -1),reason,marks+[net]


def verify(events,markets,results):
    cache={}
    count=0
    for (_,name,kind),acc in results.items():
        main=results["immediate",name,"standard"]
        omit=sorted(main.daily,key=main.daily.get,reverse=True)[:3] if kind=="ex3" else (
            ["2025-10-10"] if kind=="without_oct10" else [])
        m.check(list(acc.excluded)==omit and list(acc.daily)==list(events),"Unmatched dates")
        cash=peak=q.INITIAL
        dd=0.
        halted=False
        orders=iter(acc.orders)
        trades=iter(acc.ledger)
        for day,row in events.items():
            net=0.
            ev=row["signal"]
            if ev and not halted and day not in omit:
                cap=min(o.f.TICKET,cash*o.f.PLAN["limit"])
                order=next(orders)
                at=ev["immediate"]
                m.check(order[:3]==(day,at,ev["asset"]),"Unexpected order")
                match(cap,order[6])
                key=(name,day,cap)
                if key not in cache:
                    cache[key]=transaction(markets[day],at,cap,WINDOWS[name])
                outcome=cache[key]
                m.check(order[7]==bool(outcome),"Missing execution")
                if outcome:
                    entry=next(trades)
                    actual=entry[-1]
                    fields,reason,marks=outcome
                    m.check(entry[:3]==order[:3] and reason==actual.reason,"Wrong trade")
                    for k,v in fields.items():
                        match(v,getattr(actual,k))
                    np.testing.assert_allclose(marks,actual.marks,atol=1e-7,rtol=0.)
                    for value in marks:
                        peak=max(peak,cash+value)
                        dd=max(dd,1-(cash+value)/peak)
                    halted=bool(fields["left"] or dd>=q.HALT)
                    count+=1
                    net=fields["net"]
                match(net,order[-1])
            cash+=net
            match(acc.daily[day],net)
        m.check(next(trades,None) is None and next(orders,None) is None and bool(acc.halt)==halted,
                "Unverified trades")
        match(acc.cash,cash)
        match(acc.drawdown,dd)
    return count
