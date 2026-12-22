"""One inventory per symbol. Fixed reserve, minute liquidation marks and matched reactive clock."""
from dataclasses import dataclass
import numpy as np
from through126 import ROOT,DAYS,m,o,STEP,UNIT,tape,bid,ready94
import through126 as src
import check108 as check

SCENARIOS=(*o.SCENARIOS,"full")
METHODS=("limit","react")
TICKET=float(o.f.TICKET)
CASH=float(o.f.PLAN["initial_cash"])
STOP=o.f.PLAN["stop"]
WINDOWS={"older":DAYS[:276],"recent":DAYS[276:],"all":DAYS}


@dataclass
class Trade:
    at:int
    price:float
    start:int
    paid:float
    qty:float
    trigger:int
    reason:str
    sale:int
    last:int
    left:float
    gross:float
    fee:float
    slip:float
    net:float
    marks:np.ndarray


def rates(sc):
    return o.f.rates("normal" if sc=="full" else sc)


def choose(events,close,sc):
    delay=rates(sc)[0]
    for event in events:
        at,minute,price=event[:3]
        m.check(at<minute<at+STEP and price==bid(close[at-1]),"Bad bid evidence")
        if minute>=at+delay and (sc=="full" or close[at+delay-1]>price):
            return event
    return None


def enter(book,event,sc,method):
    t,minute,price,count,first,last,amount=event
    delay,share,buy,_=rates(sc)
    if method=="limit":
        m.check(count>0 and minute*UNIT<=first<=last<(minute+1)*UNIT,"Trade-through clocks")
        qty=min(TICKET/(buy*price),amount/1e8*(1. if sc=="full" else share))
        return minute,qty*price,qty
    m.check(method=="react","Unknown entry")
    when=t+STEP+delay
    spent,qty,_,_=check.take(book.buy,when*UNIT,(when+1)*UNIT,TICKET/buy,share)
    return when,spent,qty


def execute(book,event,sc,method):
    first,spent,qty=enter(book,event,sc,method)
    if not qty:
        return None
    t=event[0]
    delay,share,buy,sell=rates(sc)
    paid=spent*buy
    price=event[2] if method=="limit" else spent/qty
    m.check(0<paid<=TICKET+1e-8 and t<first<t+60,"Bad entry")
    trigger=t+60
    reason="time"
    breach=np.flatnonzero(book.close[first:trigger]<=price*(1-STOP))
    if len(breach):
        trigger=first+int(breach[0])+1
        reason="risk"
    sale=trigger+delay
    sold,got,times,partial=check.take(book.sell,sale*UNIT,1440*UNIT,qty,share)
    left=qty-sold if sold<(1.-1e-12)*qty else 0.
    last=1439 if left else times[-1]//UNIT
    net=got*sell-paid
    gross=got-spent
    slip=o.f.PLAN["scenarios"]["normal" if sc=="full" else sc][2]
    fee=o.f.PLAN["fee"]*(spent*(1+slip)+got*(1-slip))
    cost=slip*(spent+got)
    marks=book.close[first:last+1]*qty*sell-paid
    used=value=0.
    for j in range(sale,last):
        used,value=partial.get(j,(used,value))
        marks[j-first]=(value+(qty-used)*book.close[j])*sell-paid
    marks[-1]=net
    m.check(first<trigger<sale<=last<1440 and abs(gross-fee-cost-net)<1e-7,"Invalid ledger")
    return Trade(t,price,first,paid,qty,trigger,reason,sale,last,left,gross,fee,cost,net,marks)


def outcomes():
    info=ready94.load(ROOT/"events.json")
    m.check(info["code"]==src.version() and info["pairs"]==len(info["results"]),"Changed evidence")
    files=tape.manifest()
    alltx={(sc,method):{} for sc in SCENARIOS for method in METHODS}
    seen=set()
    for item in info["results"]:
        day,asset,events=item["day"],item["asset"],item["events"]
        m.check((day,asset) not in seen and events==sorted(events) and day in DAYS and asset in m.ASSETS,
                "Invalid chronology")
        seen.add((day,asset))
        if not events:
            continue
        book=tape.read(day,asset,files)
        for sc in SCENARIOS:
            event=choose(events,book.close,sc)
            if event is None:
                continue
            for method in METHODS:
                tx=execute(book,event,sc,method)
                alltx[sc,method].setdefault(day,[]).append((asset,event[0],tx))
    return alltx


def path(trades):
    m.check(len({k for k,_,_ in trades})==len(trades)<=len(m.ASSETS),"Duplicate reserve")
    values=np.zeros(1440)
    for _,_,tx in trades:
        if tx is not None:
            values[tx.start:tx.last+1]+=tx.marks
            values[tx.last+1:]+=tx.net
    return values


def account(days,events,omit=()):
    peak=cash=CASH
    daily={}
    ledger=[]
    high=0.
    halt=""
    attempts=0
    active=0
    for day in days:
        daily[day]=0.
        if day in omit or day not in events or halt:
            continue
        m.check(cash>=TICKET*len(m.ASSETS),"Insufficient reserves")
        trades=events[day]
        attempts+=len(trades)
        active+=int(any(tx is not None for _,_,tx in trades))
        curve=path(trades)
        equity=cash+curve
        peaks=np.maximum.accumulate(np.r_[peak,equity])[1:]
        high=max(high,float((1-equity/peaks).max()))
        peak=float(peaks[-1])
        daily[day]=float(curve[-1])
        cash+=daily[day]
        for k,_,tx in trades:
            if tx is not None:
                ledger.append((day,k,tx))
                if tx.left>0:
                    halt="inventory "+day
        if not halt and high>=.02:
            halt="drawdown "+day
    def total(field):
        return float(sum(getattr(t,field) for _,_,t in ledger))
    m.check(abs(total("net")-cash+CASH)<1e-7 and abs(sum(daily.values())-cash+CASH)<1e-7,"Bad net")
    stats=dict(days=len(days),attempts=attempts,active=active,filled=len(ledger),missed=attempts-len(ledger),
               winners=sum(int(tx.net>0) for _,_,tx in ledger),partial=sum(int(tx.paid<TICKET-1e-8) for _,_,tx in ledger),
               stopped=sum(tx.reason=="risk" for _,_,tx in ledger),residual=sum(int(tx.left>0) for _,_,tx in ledger),
               net=cash-CASH,drawdown_pct=high*100,return_pct=(cash/CASH-1)*100,halt=halt,
               gross=total("gross"),fees=total("fee"),slippage=total("slip"),paid=total("paid"))
    return stats,daily,ledger
