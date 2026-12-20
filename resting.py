"""Research-only passive price limits. There is no exchange order interface."""
from dataclasses import dataclass
import math
import numpy as np

from engine import Costs
from market import utc
from minute_audit import MINUTE
from staging import tranche


@dataclass(frozen=True)
class Limits:
    discount: float
    profit: float=.006
    expiry: int=120
    penetration: float=.0001
    confirmation: bool=False
    max_hold: int | None=None

    def __post_init__(self):
        if not (0<self.discount<1 and 0<self.profit<1 and 0<=self.penetration<1
                and isinstance(self.expiry,int) and 1<=self.expiry<=180):
            raise ValueError("Invalid resting prices or expiry")
        if self.max_hold is not None and (not isinstance(self.max_hold,int) or self.max_hold<5):
            raise ValueError("Need five prior minutes before a short timed exit")


def available(bar,price,buy,limits,participation):
    """Crossing and opposing turnover are proxies. Queue priority is unknown."""
    _,high,low,close,turnover,_,volume,takers=bar
    if buy:
        threshold=price*(1-limits.penetration)
        if low>=threshold or (limits.confirmation and close>=threshold):
            return 0.
        opposite=turnover-takers
    else:
        threshold=price*(1+limits.penetration)
        if high<=threshold or (limits.confirmation and close<=threshold):
            return 0.
        opposite=takers
    return participation*min(volume,max(0.,opposite)/price)


def execute(bars,reference,budget,cap,rule,limits,market,*,offset=0,include_gaps=False):
    """Separate resting fills from timed liquidation. One attempt per side per minute."""
    if (not 61<=len(bars)<=241 or (len(bars)-1)%15 or limits.expiry>len(bars)-31 or
            not 0<reference<math.inf or not 0<=budget<math.inf or not 0<=cap<math.inf):
        raise ValueError("Expected finite inputs and time for a staged exit")
    if market.delay<1 or not 0<=offset<15 or market.delay+offset>=limits.expiry:
        raise ValueError("Invalid delay")
    c=Costs(slip=market.slip)
    bid=reference*(1-limits.discount)
    ask=bid*(1+limits.profit)
    end=len(bars)-1
    switch=end if rule.switch_signal is None else rule.switch_signal+market.delay
    first=market.delay+offset
    cancel=min(limits.expiry,switch)
    curve=np.zeros(len(bars))
    requested=min(cap,budget/(1+c.fee))/bid

    def skip(reason,minute):
        return curve,(0.,0.,0.,0.,minute,minute,reason,0.,0.)

    if requested*bid<10:
        return skip("capacity",first)
    if not include_gaps and bars[first][0]<=bid:
        # A simulated post-only order would already be marketable on arrival.
        return skip("gap",first)
    for k in range(first,cancel):
        qty=min(requested,available(bars[k],bid,True,limits,market.participation))
        if qty*bid>=10:
            break
    else:
        return skip("expired",cancel)

    # Cancel unused quantity. Do not let the purchase candle also book a gain.
    paid=qty*bid*(1+c.fee)
    left=qty
    received=maker_qty=0.
    curve[k]=left*bars[k][3]*c.sell-paid
    reason=None
    steps=0
    threshold=bid*(1-rule.stop)
    timed=end if limits.max_hold is None else k+limits.max_hold+market.delay
    quarter=0.
    for i in range(k+1,end):
        op,hi,lo,close,turnover,vwap,volume,taker=bars[i]
        if bars[i-1][2]<=threshold:
            reason="stop"
        elif i>=switch and reason is None:
            reason="switch"
        elif i>=end-30 and reason is None:
            reason="time"
        elif i>=timed and reason is None:
            reason="short"
        if reason is None:
            if i>=k+1+market.delay and lo>threshold:
                # When a stop and an ask cross inside one bar assume the adverse ordering.
                sold=min(left,available(bars[i],ask,False,limits,market.participation))
                received+=sold*ask*(1-c.fee)
                maker_qty+=sold
                left-=sold
        else:
            if reason=="stop":
                amount=left
                price=min(op,vwap,threshold)
            elif reason=="short":
                depth=.02*math.fsum(b[4] for b in bars[i-5:i])/5/bars[i-1][3]
                amount,steps=tranche(left,depth,(min(end,timed+15)-i)*MINUTE,steps,30)
                price=vwap
            else:
                if i%15==0 or not steps:
                    prior=(i//15)*15
                    quarter=math.fsum(b[4] for b in bars[prior-15:prior])
                depth=.02*quarter/15/bars[i-1][3]
                deadline=end if reason=="time" else min(end,switch-market.delay+15)
                amount,steps=tranche(left,depth,(deadline-i)*MINUTE,steps,30)
                price=vwap
            sold=min(amount,volume*market.participation)
            received+=sold*price*c.sell
            left-=sold
        curve[i]=received+left*close*c.sell-paid
        if left<1e-12:
            left=0.
            curve[i:]=received-paid
            break
    # As in the primary execution model, residual inventory is written off and flagged.
    curve[end]=received-paid
    return curve,(qty,bid,paid,received,k,i,reason or "limit",left,maker_qty)


def executor(references,limits,records):
    """Adapt single-asset evening trades to the account 14 simulator."""
    def run(groups,rule,market,*,budget,capital,record):
        (t,orders),=groups
        (o,bars),=orders
        if o.time!=t:
            raise ValueError("Mismatched evening time")
        allocation=budget(capital,o.weight,o.capacity,1+Costs().fee)
        curve,result=execute(bars,references[t],allocation,o.capacity,rule,limits,market)
        qty,price,paid,received,k,i,reason,left,passive=result
        pnl=received-paid
        start,finish=utc(t+k*MINUTE),utc(t+i*MINUTE)
        records.append([utc(t),o.pair,start if qty else "",finish if qty else "",qty,
                        paid,received,reason,left,passive,pnl])
        trade=[o.pair,start,finish,qty,price,paid,received,reason,left,pnl]
        record(t,capital+curve)
        ret=pnl/capital
        stats=[market.label,"passive",int(qty>0),int(qty>0),ret,None,None,None,int(left>0)]
        return stats,[trade],{utc(t)[:10]:ret}
    return run
