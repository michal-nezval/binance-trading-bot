"""Single-position account simulator. No exchange client or real order endpoint."""
from dataclasses import dataclass,field
import math
import numpy as np

from model95 import m,o
from positions95 import position


f=o.f
INITIAL=float(f.PLAN["initial_cash"])
HALT=.02


@dataclass
class Trade:
    first:int
    trigger:int
    sale:int
    last:int
    reason:str
    paid:float
    qty:float
    price:float
    left:float
    gross:float
    fees:float
    slip:float
    net:float
    buy_first:int
    buy_last:int
    sell_first:int
    sell_last:int
    marks:np.ndarray
    forecasts:list


def exit_rule(close,slot,first,qty,paid,price,scenario,predict):
    """The callback gets only the current decision index and known position state."""
    high,low=0.,math.inf
    observed=[]
    for when in range(first+1,f.END+1):
        mark=close[when-1]
        if mark<=price*(1-f.PLAN["stop"]):
            return when,"risk",observed
        if when==f.END:
            return when,"close",observed
        if when%f.STEP:
            continue
        t=when//f.STEP
        high,low=max(high,mark),min(low,mark)
        inputs=position(*(np.array([x]) for x in (t-slot,t,paid,qty,price,mark,high,low)),
                        scenario=scenario)
        value,prob,base=predict(t,inputs)
        m.check(math.isfinite(value) and 0<=prob<=1 and 0<=base<=1,"Invalid seller response")
        observed.append((when,value,prob,base))
        if value>0:
            return when,"model",observed
    raise ValueError("No feasible end-of-day decision")


def sell_checks(market,observed,price,qty,scenario):
    """After the decisions, score selling now versus one more step on identical inventory."""
    if not observed:
        return []
    delay,share,_,sell=f.rates(scenario)
    when=np.array([r[0] for r in observed],dtype=np.int64)
    offsets=np.arange(f.STEP,dtype=np.int64)
    risk=market.close[when[:,None]+offsets]<=price*(1-f.PLAN["stop"])
    wait=when+np.where(risk.any(1),risk.argmax(1)+1,f.STEP)
    cash=market.sell.take(np.column_stack([when,wait])+delay,1440,qty,share).got*sell
    return [(*r,float(delta)) for r,delta in zip(observed,cash[:,0]-cash[:,1],strict=True)]


def order(market,slot,budget,scenario,predict,diagnostics=True):
    m.check(0<=slot<o.N and f.PLAN["minimum_submitted"]<=budget<=f.TICKET,"Invalid order")
    delay,share,buy,sell=f.rates(scenario)
    first=int(slot)*f.STEP+delay
    fill=market.buy.take(first,first+1,budget/buy,share)
    if not fill.used:
        return None
    qty,spent=float(fill.got),float(fill.used)
    price=spent/qty
    paid=min(budget,spent*buy)
    when,reason,observed=exit_rule(market.close,slot,first,qty,paid,price,scenario,predict)
    sale=when+delay
    exit_fill=market.sell.take(sale,1440,qty,share)
    received=float(exit_fill.got)
    left=max(0.,qty-float(exit_fill.used))
    if left<=qty*1e-12:
        left=0.
    last=1439 if left else int(exit_fill.last_us)//f.MINUTE
    m.check(first<when<sale<=last<1440 and paid>0,"Invalid execution timing")
    # Equity at each closed minute, including the delay and partial liquidation.
    marks=market.close[first:last+1]*qty*sell-paid
    if last>sale:
        through=market.sell.take(sale,np.arange(sale+1,last+1),qty,share)
        marks[sale-first:-1]=(through.got+(qty-through.used)*market.close[sale:last])*sell-paid
    net=received*sell-paid
    marks[-1]=net
    gross=received-spent
    slip_rate=f.PLAN["scenarios"][scenario][2]
    fees=f.PLAN["fee"]*(spent*(1+slip_rate)+received*(1-slip_rate))
    slip=slip_rate*(received+spent)
    m.check(math.isclose(gross-fees-slip,net,abs_tol=1e-8),"Cost mismatch")
    checks=sell_checks(market,observed,price,qty,scenario) if diagnostics else []
    return Trade(first,when,sale,last,reason,paid,qty,price,left,gross,fees,slip,net,
                 int(fill.first_us),int(fill.last_us),int(exit_fill.first_us),
                 int(exit_fill.last_us),marks,checks)


@dataclass
class Account:
    arm:str
    scenario:str
    protected:bool=True
    excluded:tuple=()
    diagnostics:bool=True
    cash:float=INITIAL
    peak:float=INITIAL
    drawdown:float=0.
    halt:str=""
    daily:dict=field(default_factory=dict)
    ledger:list=field(default_factory=list)
    orders:list=field(default_factory=list)
    sales:list=field(default_factory=list)

    def day(self,day,scores,prob,base,market,predict):
        m.check(day not in self.daily and scores.shape==prob.shape==base.shape==(o.N,len(m.ASSETS))
                and np.isfinite(scores).all() and ((0<=prob)&(prob<=1)&(0<=base)&(base<=1)).all(),
                "Incomplete day")
        if self.daily:
            m.check(m.stamp(day)-m.stamp(next(reversed(self.daily)))==86400000,"Skipped day")
        self.daily[day]=0.
        if day in self.excluded or self.halt:
            return
        start=self.cash
        locked=-1
        for i in np.flatnonzero(scores.max(1)>0):
            minute=int(i)*f.STEP
            if minute<=locked:
                continue
            a=int(np.argmax(scores[i]))
            ticket=min(f.TICKET,self.cash*f.PLAN["limit"])
            if ticket<f.PLAN["minimum_submitted"]:
                self.halt="capital "+day
                break
            trade=order(market(a),int(i),ticket,self.scenario,lambda t,state:predict(a,t,state),
                        diagnostics=self.diagnostics)
            decision=(day,minute,m.ASSETS[a])
            self.orders.append((*decision,float(scores[i,a]),float(prob[i,a]),float(base[i,a]),
                                ticket,trade is not None,0. if trade is None else trade.net))
            if trade is None:
                continue
            m.check(locked<minute<trade.first and trade.paid<=ticket<=self.cash,"Concurrent position")
            locked=trade.last
            equity=self.cash+trade.marks
            peaks=np.maximum.accumulate(np.r_[self.peak,equity])[1:]
            self.drawdown=max(self.drawdown,float((1-equity/peaks).max()))
            self.peak=float(peaks[-1])
            self.cash+=trade.net
            self.sales.extend([(*decision,*row) for row in trade.forecasts])
            trade.forecasts=[]
            trade.marks=None
            self.ledger.append((*decision,ticket,trade))
            if trade.left or (self.protected and self.drawdown>=HALT):
                self.halt=("inventory" if trade.left else "drawdown")+" "+day
                break
        self.daily[day]=self.cash-start

    def summary(self):
        total=self.cash-INITIAL
        gross,fees,slip,net=[math.fsum(getattr(t,key) for *_,t in self.ledger)
                             for key in ("gross","fees","slip","net")]
        m.check(abs(net-total)<1e-7 and abs(gross-fees-slip-net)<1e-7 and
                abs(math.fsum(self.daily.values())-net)<1e-7,"Unbalanced account")
        return dict(net=total,gross=gross,fees=fees,slippage=slip,
                    return_pct=100*total/INITIAL,drawdown_pct=100*self.drawdown,
                    days=len(self.daily),active_days=len({r[0] for r in self.ledger}),
                    submitted=len(self.orders),filled=len(self.ledger),missed=len(self.orders)-len(self.ledger),
                    winners=sum(int(t.net>0) for *_,t in self.ledger),
                    partial=sum(int(t.paid<cap-1e-8) for *_,cap,t in self.ledger),
                    residual=sum(int(t.left>0) for *_,t in self.ledger),halt=self.halt)
