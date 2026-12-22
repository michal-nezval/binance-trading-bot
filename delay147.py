"""Intraminute execution on audited broad3 print ladders, with minute risk accounting."""
from bisect import bisect_left
from types import SimpleNamespace
import math
import numpy as np
import fills141 as audit
from fills141 import e,m,MIN,FEE,match

SEC=MIN//60
END=1440*MIN
ROOT=m.BASE/"reports/delay147"
LAGS=tuple(range(60,181))
MODES=("paired","fixed","buy","sell")
ARMS={"model":(500,"learned"),"ten":(500,"ten"),"large":(2000,"learned")}


def clocks(days):
    rng=np.random.default_rng(147)
    return {d:tuple(zip(rng.permutation(LAGS).tolist(),rng.permutation(LAGS).tolist())) for d in sorted(days)}


def delays(mode,i,pairs):
    m.check(mode in MODES and 0<=i<len(LAGS),"Invalid clock")
    if mode=="paired":
        return pairs[i]
    return (60 if mode=="sell" else LAGS[i],60 if mode=="buy" else LAGS[i])


def take(side,start,end,cap,share):
    lo=bisect_left(side.times,start)
    hi=bisect_left(side.times,end)
    if lo==hi:
        return 0.,0.,-1,-1
    scale=share/1e8
    units=min(cap/scale,int(side.amount[hi]-side.amount[lo]))
    nearest=round(units)
    if abs(units-nearest)<=2*math.ulp(float(units)):
        units=nearest
    j=bisect_left(side.amount,int(side.amount[lo])+math.ceil(units),lo+1,hi+1)-1
    m.check(lo<=j<hi,"Unreachable size")
    fraction=(units-int(side.amount[j]-side.amount[lo]))/int(side.amount[j+1]-side.amount[j])
    got=int(side.other[j]-side.other[lo])+fraction*int(side.other[j+1]-side.other[j])
    return min(cap,units*scale),got*scale,int(side.times[lo]),int(side.times[j])


def simulate(book,key,cap,rule,name,x,models,latency):
    t=key[1]
    delay,exit_delay=latency
    m.check(delay in LAGS and exit_delay in LAGS and name in ("ten","learned") and 0<cap<=2000,
            "Unsupported order")
    begin=t*MIN+delay*SEC
    cutoff=begin+MIN
    first=begin//MIN
    boundary=(first+1)*MIN
    buy=(1+FEE)*(1+rule.slip)
    sell=(1-FEE)*(1-rule.slip)
    part=take(book.buy,begin,boundary,cap/buy,rule.share)
    stop=part[1]>0 and book.close[first]<=part[0]/part[1]*(1-e.o.f.PLAN["stop"])
    if stop or boundary==cutoff:
        complete=part
    else:
        complete=take(book.buy,begin,cutoff,cap/buy,rule.share)
    spent,qty,bfirst,blast=complete
    if not qty:
        return None
    paid=min(cap,spent*buy)
    price=spent/qty
    if stop:
        trigger,reason=first+1,"risk"
    else:
        # First boundary was tested against the partial inventory. The next
        # minute boundary always has the final size of this purchase.
        trigger,reason=e.decision(name,key,x,models,book,price,SimpleNamespace(sale=first+1-t))
    sale=trigger*MIN+exit_delay*SEC
    sold,got,sfirst,slast=take(book.sell,sale,END,qty,rule.share)
    left=qty-sold if sold<qty*(1-1e-12) else 0.
    last=1439 if left else slast//MIN
    marks=book.close[first:last+1]*qty*sell-paid
    marks[0]=book.close[first]*part[1]*sell-min(cap,part[0]*buy)
    for j in range(sale//MIN,last):
        used,received,_,_=take(book.sell,sale,(j+1)*MIN,qty,rule.share)
        marks[j-first]=(received+(qty-used)*book.close[j])*sell-paid
    net=got*sell-paid
    marks[-1]=net
    fees=FEE*((1+rule.slip)*spent+(1-rule.slip)*got)
    slip=rule.slip*(spent+got)
    return e.q.Trade(first,trigger,sale//MIN,last,reason,paid,qty,price,left,got-spent,fees,slip,net,
                     bfirst,blast,sfirst,slast,marks,[])


def verify(book,key,cap,rule,name,x,models,latency,tx):
    t=key[1]
    begin=t*MIN+latency[0]*SEC
    first=begin//MIN
    limit=cap/((1+FEE)*(1+rule.slip))
    spent,qty,buys,purchases=audit.take(book.buy,begin,begin+MIN,limit,rule.share)
    m.check(bool(buys)==bool(tx),"Entry disagreement")
    if not buys:
        return
    trigger=t+(10 if name=="ten" else 60)
    reason="ten" if name=="ten" else "hour"
    cost=held=0.
    for j in range(first,trigger):
        cost,held=purchases.get(j,(cost,held))
        if not held:
            continue
        if book.close[j]<=cost/held*(1-e.o.f.PLAN["stop"]):
            trigger,reason=j+1,"risk"
            break
        age=j+1-t
        if name=="learned" and age in e.l.AGES:
            fit=models[str(age)]["delta"]
            values=x[(*key,age)].tolist()
            values.append(float(np.float32(book.close[j]/(cost/held)-1))/values[0])
            gain=fit["coef"][0]+sum(c*(v-mu)/sd for c,v,mu,sd in
                 zip(fit["coef"][1:],values,fit["mean"],fit["sd"],strict=True))
            if gain>0:
                trigger,reason=j+1,"learned"
                break
    sale=trigger*MIN+latency[1]*SEC
    used,got,times,sales=audit.take(book.sell,sale,END,held,rule.share)
    left=held-used if used<held*(1-1e-12) else 0.
    last=1439 if left else times[-1]//MIN
    m.check((tx.first,tx.trigger,tx.reason,tx.sale,tx.last)==(first,trigger,reason,sale//MIN,last),"Clock drift")
    m.check((tx.buy_first,tx.buy_last)==(buys[0],buys[bisect_left(buys,trigger*MIN)-1])
            and (tx.sell_first,tx.sell_last)==((times[0],times[-1]) if times else (-1,-1)),"Different prints")
    buy=(1+rule.slip)*(1+FEE)
    sell=(1-rule.slip)*(1-FEE)
    for field,v in dict(price=cost/held,paid=cost*buy,qty=held,gross=got-cost,left=left,
                        net=got*sell-cost*buy,slip=rule.slip*(cost+got),
                        fees=FEE*(cost*(1+rule.slip)+got*(1-rule.slip))).items():
        match(getattr(tx,field),v)
    spent=qty=used=received=0.
    for j in range(first,last):
        if j<trigger:
            spent,qty=purchases.get(j,(spent,qty))
        used,received=sales.get(j,(used,received))
        match(tx.marks[j-first],(received+(qty-used)*book.close[j])*sell-spent*buy)
    match(tx.marks[-1],tx.net)


def checked(*args):
    tx=simulate(*args)
    verify(*args,tx)
    return tx
