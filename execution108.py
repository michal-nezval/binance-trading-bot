"""Second-resolution buy windows on the fixed 104 signals. No real orders."""
from dataclasses import dataclass
from copy import copy
import numpy as np
import replay104 as p
from replay104 import r,m,o,s,a
from rebound103 import q

ROOT=m.BASE/"reports/timing108"
SEC=1_000_000
MIN=o.f.MINUTE
FEE=o.f.PLAN["fee"]
SLIP=o.f.PLAN["scenarios"]["normal"][2]
SHARE=o.f.PLAN["scenarios"]["normal"][1]
_,THIN,HIGH=o.f.PLAN["scenarios"]["thin"]


@dataclass(frozen=True)
class Window:
    start:int
    end:int
    sale:int=1
    share:float=SHARE
    slip:float=SLIP

    def __post_init__(self):
        m.check(0<self.start<self.end and self.start//60==(self.end-1)//60
                and self.end<=240 and self.sale in (1,3)
                and 0<self.share<=1 and 0<=self.slip<1,"Invalid timing")


WINDOWS=dict(early=Window(15,60),middle=Window(30,60),early_thin=Window(15,60,1,THIN,HIGH),
             early_slow_sale=Window(15,60,3),normal=Window(60,120),late=Window(180,240,3),
             slow_buy=Window(180,240),slow_sale=Window(60,120,3),
             thin=Window(60,120,1,THIN,HIGH),half=Window(60,120,1,THIN),
             higher_slip=Window(60,120,1,SHARE,HIGH),matched=Window(60,105))
PRIMARY=("early","middle","early_thin","early_slow_sale")


def buy(side,minute,cap,rule):
    # Reuse the cumulative executor with two temporary boundaries. Never mutate the tape.
    interval=copy(side)
    offsets=np.array([rule.start,rule.end],dtype=np.int64)*SEC
    interval.boundaries=np.searchsorted(side.times,int(minute)*MIN+offsets)
    return interval.take(0,1,cap,rule.share)


def order(market,minute,budget,rule):
    m.check(20<=minute<=1335 and minute%5==0 and o.f.PLAN["minimum_submitted"]<=budget<=o.f.TICKET,
            "Bad signal or capital")
    rate=(1+FEE)*(1+rule.slip)
    sell=(1-FEE)*(1-rule.slip)
    fill=buy(market.buy,minute,budget/rate,rule)
    if not fill.used:
        return None
    qty,spent=float(fill.got),float(fill.used)
    paid=min(budget,spent*rate)
    px=spent/qty
    first=minute+rule.start//60
    end=minute+60
    risk=np.flatnonzero(market.close[first:end]<=px*(1-o.f.PLAN["stop"]))
    trigger=first+int(risk[0])+1 if len(risk) else end
    sale=trigger+rule.sale
    proceeds=market.sell.take(sale,1440,qty,rule.share)
    left=max(0.,qty-float(proceeds.used))
    if left<=qty*1e-12:
        left=0.
    last=1439 if left else int(proceeds.last_us)//MIN
    m.check(first<trigger<=end and trigger<sale<=last<1440 and paid>0,"Clock mismatch")
    received=float(proceeds.got)
    marks=market.close[first:last+1]*qty*sell-paid
    if last>sale:
        through=market.sell.take(sale,np.arange(sale+1,last+1),qty,rule.share)
        marks[sale-first:-1]=(through.got+(qty-through.used)*market.close[sale:last])*sell-paid
    gross=received-spent
    fees=FEE*(spent*(1+rule.slip)+received*(1-rule.slip))
    slip=rule.slip*(received+spent)
    net=received*sell-paid
    marks[-1]=net
    return q.Trade(first,trigger,sale,last,"risk" if len(risk) else "hour",paid,qty,px,left,gross,fees,
                   slip,net,int(fill.first_us),int(fill.last_us),int(proceeds.first_us),
                   int(proceeds.last_us),marks,[])


def replay(events,markets,name,excluded=()):
    rule=WINDOWS[name]
    acc=q.Account("immediate",name,excluded=excluded,diagnostics=False)
    for day,row in events.items():
        acc.daily[day]=0.
        ev=row["signal"]
        if not ev or acc.halt or day in excluded:
            continue
        minute,asset=ev["immediate"],ev["asset"]
        cap=min(o.f.TICKET,acc.cash*o.f.PLAN["limit"])
        tx=order(markets[day],minute,cap,rule)
        acc.orders.append((day,minute,asset,1.,0.,0.,cap,tx is not None,0. if tx is None else tx.net))
        if tx is None:
            continue
        equity=acc.cash+tx.marks
        peaks=np.maximum.accumulate(np.r_[acc.peak,equity])[1:]
        acc.drawdown=max(acc.drawdown,float((1-equity/peaks).max()))
        acc.peak=float(peaks[-1])
        before=acc.cash
        acc.cash+=tx.net
        acc.daily[day]=acc.cash-before
        acc.ledger.append((day,minute,asset,cap,tx))
        if tx.left or acc.drawdown>=q.HALT:
            acc.halt=("inventory" if tx.left else "drawdown")+" "+day
    return acc


def accounts(events,markets):
    results={}
    for name in WINDOWS:
        main=replay(events,markets,name)
        omit=tuple(sorted(main.daily,key=main.daily.get,reverse=True)[:3])
        results["immediate",name,"standard"]=main
        results["immediate",name,"ex3"]=replay(events,markets,name,omit)
        if r.OUTLIER in events:
            results["immediate",name,"without_oct10"]=replay(events,markets,name,(r.OUTLIER,))
    return results
