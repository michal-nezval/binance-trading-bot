"""Short closed purchase windows and an exact split of realized return changes."""
from types import SimpleNamespace
from bisect import bisect_left
import numpy as np
import delay147 as d
from delay147 import e,m,MIN,SEC,FEE

CLOCKS=dict(standard=(60,120,60),early=(15,60,60),equal=(60,105,60),later=(30,60,60),
            both=(15,60,15),sale=(60,120,15))


def execute(book,key,cap,rule,name,x,models,clock):
    start,end,lag=clock
    t=key[1]
    m.check(0<start<end<=120 and start//60==(end-1)//60 and lag in (15,60)
            and 0<cap<=2000 and name in ("ten","learned"),"Unsupported order")
    first=t+start//60
    buy=(1+FEE)*(1+rule.slip)
    sell=(1-FEE)*(1-rule.slip)
    spent,qty,b0,b1=d.take(book.buy,t*MIN+start*SEC,t*MIN+end*SEC,cap/buy,rule.share)
    if not qty:
        return None
    paid=min(cap,spent*buy)
    px=spent/qty
    trigger,reason=e.decision(name,key,x,models,book,px,SimpleNamespace(sale=first-t))
    sale=trigger*MIN+lag*SEC
    sold,got,s0,s1=d.take(book.sell,sale,d.END,qty,rule.share)
    left=qty-sold if sold<qty*(1-1e-12) else 0.
    last=1439 if left else s1//MIN
    marks=book.close[first:last+1]*qty*sell-paid
    for j in range(sale//MIN,last):
        used,proceeds,_,_=d.take(book.sell,sale,(j+1)*MIN,qty,rule.share)
        marks[j-first]=(proceeds+(qty-used)*book.close[j])*sell-paid
    net=got*sell-paid
    marks[-1]=net
    return e.q.Trade(first,trigger,sale//MIN,last,reason,paid,qty,px,left,got-spent,
                     FEE*(spent*(1+rule.slip)+got*(1-rule.slip)),rule.slip*(spent+got),net,
                     b0,b1,s0,s1,marks,[])


def checked(book,key,cap,rule,name,x,models,clock):
    tx=execute(book,key,cap,rule,name,x,models,clock)
    start,end,lag=clock
    stop=key[1]*MIN+end*SEC
    # The independent 147 verifier ordinarily reads 60s of buys. Cut just its
    # buy tape at the fixed deadline, leaving the full sell tape untouched.
    side=book.buy
    n=bisect_left(side.times,stop)
    truncated=SimpleNamespace(times=side.times[:n],amount=side.amount[:n+1],other=side.other[:n+1])
    market=SimpleNamespace(buy=truncated,sell=book.sell,close=book.close)
    d.verify(market,key,cap,rule,name,x,models,(start,lag),tx)
    if tx:
        m.check(key[1]*MIN+start*SEC<=tx.buy_first<=tx.buy_last<stop,"Buy clock drift")
    return tx


def split(a,b):
    """Early a minus standard b. Effective prices include fees and slippage."""
    if a is None or b is None:
        return ((a.net if a else 0.)-(b.net if b else 0.),0.,0.)
    shared=min(a.paid,b.paid)
    size=(a.paid-shared)*a.net/a.paid-(b.paid-shared)*b.net/b.paid
    qa,qb=a.qty/a.paid,b.qty/b.paid
    va,vb=(a.paid+a.net)/a.qty,(b.paid+b.net)/b.qty
    entry=shared*(qa-qb)*(va+vb)/2
    exit_price=shared*(qa+qb)*(va-vb)/2
    e.match(size+entry+exit_price,a.net-b.net)
    return size,entry,exit_price


def attribution(early,standard):
    a,b=({day:trade for day,*_,trade in acc.ledger} for acc in (early,standard))
    days=sorted(set(a)|set(b))
    parts=[split(a.get(k),b.get(k)) for k in days]
    size,entry,exit_price=np.sum(parts,axis=0).tolist()
    e.match(size+entry+exit_price,early.cash-standard.cash)
    both=set(a)&set(b)
    def risk(x,k):
        return k in x and x[k].reason=="risk"
    return dict(size=size,entry=entry,exit_price=exit_price,common=len(both),
                cheaper=sum(bool(a[k].price<b[k].price) for k in both),
                risk_early_only=[k for k in days if risk(a,k) and not risk(b,k)],
                risk_standard_only=[k for k in days if not risk(a,k) and risk(b,k)])
