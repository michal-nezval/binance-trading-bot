"""Chronological, independent paper alternatives on a single USDC pair and UTC day."""
from dataclasses import dataclass
import numpy as np

from intraday40 import PLAN, TICKET, rates
from market92 import MINUTE, check

UNITS=100_000_000
STEP=5
END=PLAN["last_sell_decision"]*15
DECISIONS=np.arange(0,END,STEP,dtype=np.int64)
SALES=DECISIONS+STEP


def cumulative(values):
    """Keep 8-decimal base and quote amounts in integers to avoid cancellation."""
    scaled=values.astype(np.float64,copy=False)*UNITS
    rounded=np.rint(scaled)
    check(np.isfinite(scaled).all() and (rounded>0).all() and
          (np.abs(rounded-scaled)<=np.spacing(scaled)*2).all() and (rounded<2**51).all(),
          "Unsupported trade precision")
    total=np.empty(len(values)+1,dtype=np.int64)
    total[0]=0
    np.cumsum(rounded.astype(np.int64),out=total[1:])
    check((total[1:]>total[:-1]).all(),"Daily volume overflow")
    return total


@dataclass
class Fill:
    used: np.ndarray
    got: np.ndarray
    first_us: np.ndarray
    last_us: np.ndarray


class Ladder:
    """Cumulative volume of prints on one side. Each query is an independent scenario."""
    def __init__(self,times,amount,other):
        check(times.ndim==1 and times.shape==amount.shape==other.shape and
              (times>=0).all() and (times<1440*MINUTE).all() and
              (times==times.astype(np.int64)).all() and (np.diff(times)>=0).all(),
              "Invalid daily tape")
        self.times=times.astype(np.int64)
        self.boundaries=np.searchsorted(self.times,np.arange(1441,dtype=np.int64)*MINUTE)
        self.amount=cumulative(amount)
        self.other=cumulative(other)

    def take(self,start,until,cap,share):
        start,until,cap=np.broadcast_arrays(start,until,cap)
        check(np.issubdtype(start.dtype,np.integer) and np.issubdtype(until.dtype,np.integer)
              and (start>=0).all() and (start<until).all() and (until<=1440).all()
              and (cap>=0).all() and np.isfinite(cap).all() and 0<share<=1,"Invalid fill request")
        lo=self.boundaries[start]
        hi=self.boundaries[until]
        active=(hi>lo)&(cap>0)
        used=np.zeros(cap.shape)
        got=np.zeros_like(used)
        first=np.full(cap.shape,-1,dtype=np.int64)
        last=first.copy()
        if active.any():
            a,b=lo[active],hi[active]
            scale=share/UNITS
            available=self.amount[b]-self.amount[a]
            requested=cap[active]
            spent=np.minimum(requested,available*scale)
            # Round up only the search index. The final print is consumed fractionally.
            raw=spent/scale
            rounded=np.rint(raw)
            raw=np.where(np.abs(rounded-raw)<=2*np.spacing(raw),rounded,raw)
            check((raw<2**53).all(),"Order precision exceeded")
            required=np.minimum(np.maximum(1,np.ceil(raw).astype(np.int64)),available)
            until_idx=np.searchsorted(self.amount,self.amount[a]+required)
            k=until_idx-1
            fraction=(raw-(self.amount[k]-self.amount[a]))/(self.amount[k+1]-self.amount[k])
            value=(self.other[k]-self.other[a])+np.clip(fraction,0.,1.)*(self.other[k+1]-self.other[k])
            used[active]=spent
            got[active]=value*scale
            first[active]=self.times[a]
            last[active]=self.times[k]
        return Fill(used,got,first,last)


@dataclass
class Entries:
    paid: np.ndarray
    qty: np.ndarray
    price: np.ndarray
    deadline: np.ndarray
    fills: Fill


@dataclass
class Outcomes:
    entry: Entries
    decision: np.ndarray
    net: np.ndarray
    left: np.ndarray
    sale: Fill

    def sell_advantage(self):
        """Positive if selling now pays more than waiting one step with risk protection."""
        active=(self.entry.qty[:,None]>0)&(SALES[None,:-1]>DECISIONS[:,None])&(
                SALES[None,:-1]<self.entry.deadline[:,None])
        return np.where(active,self.net[:,:-1]-self.net[:,1:],np.nan)


class Market:
    def __init__(self,prints,close):
        check(close.shape==(1440,) and np.isfinite(close).all() and (close>0).all(),
              "Invalid minute close")
        check(prints.ndim==2 and prints.shape[1]==5,"Expected raw price, base, quote, time, side")
        price,base,quote,t,side=prints.T
        check(np.isin(side,[0,1]).all() and (np.diff(t)>=0).all() and (price>0).all()
              and np.allclose(price*base,quote,rtol=1e-10,atol=1.1e-8),"Inconsistent prints")
        sell=side==1
        self.close=close
        self.buy=Ladder(t[~sell],quote[~sell],base[~sell])
        self.sell=Ladder(t[sell],base[sell],quote[sell])

    def entries(self,scenario,budget=TICKET):
        delay,share,buy,_=rates(scenario)
        check(0<delay<STEP and PLAN["minimum_submitted"]<=budget<=TICKET,"Unsupported order")
        first=DECISIONS+delay
        fill=self.buy.take(first,first+1,budget/buy,share)
        price=np.divide(fill.used,fill.got,out=np.zeros_like(fill.used),where=fill.got>0)
        # A minute can trigger the protective exit only after that minute has closed.
        breaches=(self.close[:END][None,:]<=price[:,None]*(1-PLAN["stop"]))&(
                  np.arange(END)[None,:]>=first[:,None])
        deadline=np.where(breaches.any(1),breaches.argmax(1)+1,END)
        return Entries(np.minimum(budget,fill.used*buy),fill.got,price,deadline,fill)

    def alternatives(self,scenario="normal",budget=TICKET):
        """Rows are candidate purchases. Columns are sale requests, never an oracle policy."""
        entry=self.entries(scenario,budget)
        delay,share,_,sell=rates(scenario)
        valid=(DECISIONS[:,None]<SALES[None,:])&(entry.qty[:,None]>0)
        when=np.minimum(entry.deadline[:,None],SALES[None,:])
        qty=np.where(valid,entry.qty[:,None],0.)
        sale=self.sell.take(when+delay,1440,qty,share)
        left=qty-sale.used
        left[left<=qty*1e-12]=0.
        # Residual inventory receives zero terminal credit and must stop a portfolio replay.
        net=np.where(valid,sale.got*sell-entry.paid[:,None],np.nan)
        return Outcomes(entry,np.where(valid,when,-1),net,left,sale)
