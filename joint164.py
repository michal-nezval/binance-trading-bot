"""Capital reservation across two signal clocks with synchronized minute marks."""
from functools import lru_cache
import math
import numpy as np
import capacity158 as base
import score163 as trend
from capacity158 import e,m,LOAD

ROOT=m.BASE/"reports/joint164"
WINDOWS=e.prior.WINDOWS
LIMITS={"alone":0,"reserve":1000,"open":2000}
MINIMUM=10


def version():
    return dict(base.version(),**{k:m.digest(m.BASE/k) for k in ("joint164.py","plan164.json",
        "reports/capacity158/result.json","reports/capacity158/audit.json","session163.py","score163.py",
        "reports/leaders163/result.json","reports/leaders163/audit.json")})


def read():
    for path,mod in ((base.ROOT,base),(trend.ROOT,trend)):
        m.check(LOAD(path/"result.json")["code"]==mod.version() and
                LOAD(path/"audit.json")["source"]==m.digest(path/"result.json"),"Input version drift")
    growth,market=trend.s.read()
    blocks,books,x,models=e.inputs()
    shocks=base.s.screened(blocks["combined"],base.s.read(),"regime")
    picks={d:r["signal"] for d,r in shocks.items() if r["signal"]}
    m.check(len(growth)==47 and len(picks)==36 and len(set(picks)&set(growth))==4,"Different schedule")
    @lru_cache(None)
    def fetch(d,k,kind,cap,cost):
        if kind=="growth":
            return trend.s.trade(market(d,k),cap,e.RULES[cost])
        book,key=books[d]
        m.check(kind=="shock" and key==(d,picks[d]["immediate"],k),"Bad instrument")
        return e.checked(book,cap,e.RULES[cost],"learned",key,x,models)
    return growth,picks,fetch


def risk(cash,peak,dd,marks):
    path=cash+marks
    high=np.maximum.accumulate(np.maximum(path,peak))
    return float(high[-1]),max(dd,float(np.max(1-path/high)))


def available(cash,peak,dd,held,marks,at,asset):
    # Exclusive prefix through minute at-1. Only completed sales release reservations.
    m.check(20<=at<=1335 and len(marks)==at,"Missing decision prefix")
    _,drawdown=risk(cash,peak,dd,marks)
    if drawdown>=e.q.HALT:
        return 0.,"drawdown"
    realized=cash
    reserved=0.
    for k,cap,tx in held:
        m.check(tx.first<at,"Unknown fill")
        if tx.last<at:
            realized+=tx.net
        elif k==asset:
            return 0.,"same_asset"
        else:
            reserved+=cap
    cap=min(2000.,.2*min(realized,cash+marks[-1]))-reserved
    if cap<MINIMUM:
        return 0.,"budget"
    return cap,"partial" if reserved else "free"


def apply(acc,d,growth,shocks,fetch):
    acc.daily[d]=0.
    if d in acc.excluded or acc.halt:
        return
    allowance=LIMITS[acc.arm]
    if (not allowance or d not in growth) and d not in shocks:
        return
    before=acc.cash
    marks=np.zeros(1440)
    held=[]
    def place(t,k,kind,cap):
        tx=fetch(d,k,kind,cap,acc.scenario)
        acc.orders.append((d,t,k,1.,0.,0.,cap,tx is not None,tx.net if tx else 0.))
        if not tx:
            return
        m.check(0<tx.paid<=cap and tx.first==t+e.RULES[acc.scenario].sale and
                len(tx.marks)==tx.last-tx.first+1,"Bad fill")
        held.append((k,cap,tx))
        acc.ledger.append((d,t,k,cap,tx))
        marks[tx.first:tx.last+1]+=tx.marks
        marks[tx.last+1:]+=tx.net
    if d in growth and allowance:
        names=growth[d]
        cap=min(allowance,before*(allowance/10000))/len(names)
        for k in names:
            place(15,k,"growth",cap)
    if d in shocks:
        sig=shocks[d]
        at,k=sig["immediate"],sig["asset"]
        cap,why=available(before,acc.peak,acc.drawdown,held,marks[:at],at,k)
        acc.sales.append((d,at,k,cap,why))
        if cap:
            place(at,k,"shock",cap)
    m.check(math.fsum(tx.paid for _,_,tx in held)<=before,"Overdrawn")
    acc.peak,acc.drawdown=risk(before,acc.peak,acc.drawdown,marks)
    acc.cash+=math.fsum(tx.net for _,_,tx in held)
    acc.daily[d]=acc.cash-before
    e.match(acc.daily[d],marks[-1])
    if any(tx.left for _,_,tx in held):
        acc.halt="inventory "+d
    elif acc.drawdown>=e.q.HALT:
        acc.halt="drawdown "+d


def verify(acc,days,growth,shocks):
    # Reconstruct the book of reservations using changes in marked value by minute.
    cash=peak=10000.
    dd=0.
    halt=""
    orders=iter(acc.orders)
    ledger=iter(acc.ledger)
    decisions=iter(acc.sales)
    for d in days:
        if halt or d in acc.excluded or d not in shocks and d not in growth:
            e.match(acc.daily[d],0.)
            continue
        updates=np.zeros(1440)
        trades=[]
        def consume(at,k,cap):
            row=next(orders)
            m.check(row[:3]==(d,at,k),"Order mismatch")
            e.match(row[6],cap)
            if not row[7]:
                e.match(row[8],0.)
                return
            day,t,asset,budget,tx=next(ledger)
            m.check((day,t,asset)==row[:3] and 0<tx.paid<=budget,"Ledger mismatch")
            e.match(budget,cap)
            e.match(row[8],tx.gross-tx.fees-tx.slip)
            trades.append((asset,cap,tx))
            updates[tx.first:tx.last+1]+=np.diff(np.r_[0.,tx.marks])
        if acc.arm!="alone" and d in growth:
            total=min(cash,10000.)*(.1 if acc.arm=="reserve" else .2)
            for asset in growth[d]:
                consume(15,asset,total/len(growth[d]))
        if d in shocks:
            sig=shocks[d]
            at,k=sig["immediate"],sig["asset"]
            current=cash+np.cumsum(updates[:at])
            recent_dd=np.max(1-current/np.maximum.accumulate(np.maximum(peak,current)))
            active={asset:cap for asset,cap,tx in trades if tx.last>=at}
            base_cash=cash+sum(tx.net for asset,cap,tx in trades if tx.last<at)
            cap=min(10000.,base_cash,current[-1])/5-sum(active.values())
            reason=("drawdown" if max(dd,recent_dd)>=.02 else "same_asset" if k in active else
                    "budget" if cap<10 else "partial" if active else "free")
            choice=next(decisions)
            m.check(choice[:3]==(d,at,k) and choice[4]==reason,"Wrong reservation")
            if reason in ("partial","free"):
                e.match(choice[3],cap)
                consume(at,k,cap)
            else:
                e.match(choice[3],0.)
        path=cash+updates.cumsum()
        high=np.maximum.accumulate(np.maximum(path,peak))
        dd=max(dd,float(((high-path)/high).max()))
        peak=float(high[-1])
        e.match(acc.daily[d],path[-1]-cash)
        cash+=acc.daily[d]
        if any(tx.left for _,_,tx in trades):
            halt="inventory "+d
        elif dd>=.02:
            halt="drawdown "+d
    for actual,expected in ((acc.cash,cash),(acc.drawdown,dd),(acc.peak,peak)):
        e.match(actual,expected)
    m.check(all(next(rows,None) is None for rows in (orders,ledger,decisions)) and halt==acc.halt,"Unmatched state")
