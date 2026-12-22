"""Shadow risk comparison. Change only the first defensive decision and its delay."""
from bisect import bisect_left
from copy import copy
from dataclasses import replace
import numpy as np
import execution135 as e
from execution135 import MIN,FEE,m
import fills141 as check

SEC=MIN//60
END=1440*MIN
STOP=e.o.f.PLAN["stop"]
ROOT=m.BASE/"reports/protect141"
ARMS=("base","tick5","close5","tick_default","tick1","tick15")
DELAYS=dict(tick5=5,close5=5,tick1=1,tick15=15)


def breach(side,base):
    start=(base.first+1)*MIN
    end=base.trigger*MIN
    a,b=np.searchsorted(side.times,[start,end])
    prices=np.diff(side.other[a:b+1])/np.diff(side.amount[a:b+1])
    crossed=np.flatnonzero(prices<=base.price*(1-STOP))
    first=int(side.times[a+crossed[0]]) if len(crossed) else None
    # Second implementation, using only prints seen up to the crossing.
    other=None
    for j in range(bisect_left(side.times,start),bisect_left(side.times,end)):
        price=int(side.other[j+1]-side.other[j])/int(side.amount[j+1]-side.amount[j])
        if price<=base.price*(1-STOP):
            other=int(side.times[j])
            break
    m.check(first==other,"Wrong tick")
    return first


def schedule(base,first,arm):
    m.check(arm in ARMS,"Bad policy")
    default=base.trigger*MIN
    if first is not None:
        m.check((base.first+1)*MIN<=first<default,"Outside open position")
    advance=first is not None and arm.startswith("tick")
    if not advance and (base.reason!="risk" or arm=="base"):
        return default,base.sale*MIN
    delay=DELAYS.get(arm,(base.sale-base.trigger)*60)
    trigger=first if advance else default
    return trigger,trigger+SEC*delay


def exit_trade(book,base,rule,trigger,sale):
    # Times for trigger and sale in Trade are floored UTC minutes for account
    # compatibility. Exact microseconds are logged separately.
    m.check(base.buy_last<(base.first+1)*MIN<=trigger<sale<=base.sale*MIN,"Causality")
    side=copy(book.sell)
    side.boundaries=np.searchsorted(side.times,[sale,END])
    fill=side.take(0,1,base.qty,rule.share)
    left=max(0.,base.qty-float(fill.used))
    if left<=base.qty*1e-12:
        left=0.
    last=1439 if left else int(fill.last_us)//MIN
    start=sale//MIN
    qty=base.qty
    spent=base.price*qty
    got=float(fill.got)
    sell=(1-FEE)*(1-rule.slip)
    marks=book.close[base.first:last+1]*qty*sell-base.paid
    if last>start:
        side.boundaries=np.r_[side.boundaries[0],book.sell.boundaries[start+1:last+1]]
        part=side.take(0,np.arange(1,last-start+1),qty,rule.share)
        marks[start-base.first:-1]=(part.got+(qty-part.used)*book.close[start:last])*sell-base.paid
    net=got*sell-base.paid
    marks[-1]=net
    return replace(base,trigger=trigger//MIN,sale=start,last=last,reason="risk",gross=got-spent,
                   fees=FEE*(spent*(1+rule.slip)+got*(1-rule.slip)),slip=rule.slip*(spent+got),
                   left=left,net=net,sell_first=int(fill.first_us),sell_last=int(fill.last_us),marks=marks)


def verify(book,base,rule,tx,sale):
    # Independent sequential fills with cash flows at each minute boundary.
    sold,got,times,partial=check.take(book.sell,sale,END,base.qty,rule.share)
    m.check((tx.sell_first,tx.sell_last)==((times[0],times[-1]) if times else (-1,-1)),"Sale timing")
    left=base.qty-sold if sold<base.qty*(1-1e-12) else 0.
    e.match(tx.left,left)
    m.check(tx.last==(1439 if left else times[-1]//MIN),"Wrong close time")
    rate=(1-rule.slip)*(1-FEE)
    used=received=0.
    values=[]
    for j in range(base.first,tx.last):
        used,received=partial.get(j,(used,received))
        values.append((received+(base.qty-used)*book.close[j])*rate-base.paid)
    e.match(tx.net,got*rate-base.paid)
    e.match(tx.gross-tx.fees-tx.slip,tx.net)
    np.testing.assert_allclose(tx.marks,values+[tx.net],rtol=0.,atol=1e-7)


def simulate(book,base,rule,first,arm):
    if base is None:
        return None,None
    when,sale=schedule(base,first,arm)
    changed=sale!=base.sale*MIN
    if changed:
        tx=exit_trade(book,base,rule,when,sale)
        verify(book,base,rule,tx,sale)
    else:
        tx=base
    info=(when,sale,int(changed),base.trigger*MIN,base.sale*MIN,base.reason,base.net,
          tx.net-base.net,int((first is not None) and when==first))
    return tx,info
