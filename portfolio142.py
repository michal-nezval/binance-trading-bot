"""One capital balance and a single synchronous path of minute equity."""
import math
import numpy as np
from markets142 import e,m

ARMS={f"{kind}_{name}":(n,name,2000) for kind,n in (("one",1),("four",4))
      for name in ("learned","hour","ten")}
ARMS["small"]=(4,"hour",125)


def apply(acc,day,event,fetch):
    acc.daily[day]=0.
    if not event or acc.halt or day in acc.excluded:
        return
    n,name,size=ARMS[acc.arm]
    assets=event["rank"][:n]
    m.check(len(assets)==len(set(assets))==n,"Duplicate position")
    cap=min(size,acc.cash*(size/e.q.INITIAL))/n
    before=acc.cash
    marks=np.zeros(1440)
    held=[]
    for asset in assets:
        tx=fetch(day,asset,cap,acc.scenario,name)
        acc.orders.append((day,event["minute"],asset,1.,0.,0.,cap,tx is not None,tx.net if tx else 0.))
        if not tx:
            continue
        m.check(0<tx.paid<=cap and len(tx.marks)==tx.last-tx.first+1,"Bad fill")
        held.append(tx)
        acc.ledger.append((day,event["minute"],asset,cap,tx))
        marks[tx.first:tx.last+1]+=tx.marks
        marks[tx.last+1:]+=tx.net
    if not held:
        return
    m.check(math.fsum(t.paid for t in held)<=n*cap+1e-8 and cap*n<=before,"Overdrawn")
    equity=before+marks
    peaks=np.maximum.accumulate(np.r_[acc.peak,equity])[1:]
    acc.peak=float(peaks[-1])
    acc.drawdown=max(acc.drawdown,float((1-equity/peaks).max()))
    acc.cash+=math.fsum(t.net for t in held)
    acc.daily[day]=acc.cash-before
    e.match(acc.cash,equity[-1])
    if any(t.left for t in held):
        acc.halt="inventory "+day
    elif acc.drawdown>=e.q.HALT:
        acc.halt="drawdown "+day


def verify(acc,days,events):
    # Rebuild a timeline from successive changes, carrying realized proceeds
    # after each exit. Check individual budgets against pre-event cash.
    n,name,size=ARMS[acc.arm]
    cash=peak=e.q.INITIAL
    dd=0.
    halt=""
    orders=iter(acc.orders)
    ledger=iter(acc.ledger)
    for day in days:
        if day not in events or day in acc.excluded or halt:
            e.match(acc.daily[day],0.)
            continue
        ev=events[day]
        budget=min(1.,cash/e.q.INITIAL)*size/n
        change=np.zeros(1440)
        flow=0.
        for asset in ev["rank"][:n]:
            order=next(orders)
            m.check(order[:3]==(day,ev["minute"],asset),"Wrong order")
            e.match(order[6],budget)
            if not order[7]:
                e.match(order[8],0.)
                continue
            d,t,k,cap,tx=next(ledger)
            m.check((d,t,k)==order[:3] and 0<tx.paid<=cap,"Wrong fill")
            e.match(cap,budget)
            value=tx.gross-tx.fees-tx.slip
            e.match(value,tx.net)
            e.match(value,order[8])
            flow+=value
            change[tx.first:tx.last+1]+=np.diff(np.r_[0.,tx.marks])
            if tx.left:
                halt="inventory "+day
        path=cash+np.cumsum(change)
        high=np.maximum.accumulate(np.maximum(path,peak))
        dd=max(dd,float(((high-path)/high).max()))
        peak=float(high[-1])
        cash+=flow
        e.match(cash,path[-1])
        e.match(acc.daily[day],flow)
        if not halt and dd>=e.q.HALT:
            halt="drawdown "+day
    m.check(next(ledger,None) is None and next(orders,None) is None and halt==acc.halt,"Ledger mismatch")
    for actual,expected in ((acc.cash,cash),(acc.peak,peak),(acc.drawdown,dd)):
        e.match(actual,expected)


def replay(days,events,fetch,arm,sc,omit=()):
    acc=e.q.Account(arm,sc,excluded=omit,diagnostics=False)
    for day in days:
        apply(acc,day,events.get(day),fetch)
    verify(acc,days,events)
    return acc


def runs(days,events,fetch,arm,sc):
    def play(omit=()):
        return replay(days,events,fetch,arm,sc,omit)
    full=play()
    omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
    accounts=dict(standard=full,ex3=play(omit))
    if e.r.OUTLIER in days:
        accounts["without_oct10"]=play((e.r.OUTLIER,))
    return accounts
