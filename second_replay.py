"""Causal second-by-second entry simulation. Historical quotes do not reconstruct an order book."""
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from engine import CAPITAL, Costs
from exits import MARKETS
from market import utc
from report import save_csv
from rsi_size import groups
from rsi_split import dataset
from seconds import COUNT, load, reconcile
from spot_archive import DAY
from technicals import guarded_budget
from risk_policy import after_stop
from reversal import VOLUME_SHARE
from staging import tranche

OUT=Path("reports/seconds")
DELAYS=(10,40,70,120)
MINIMUM=10.


@dataclass(frozen=True)
class Trial:
    delay: int
    duration: int
    directional: bool=False
    staged: bool=False
    guard: str="none"
    split: bool=False

    def __post_init__(self):
        if self.delay<0 or self.duration<=0 or self.delay+self.duration>COUNT:
            raise ValueError("Invalid execution window")
        if self.guard not in ("none","chase","fall","turn"):
            raise ValueError("Unknown reversal filter")
        if self.guard!="none" and self.delay<11:
            raise ValueError("Filter requires eleven completed seconds")
        if self.split and self.duration!=120:
            raise ValueError("Two entry slices require two 60-second windows")


def can_buy(ticks,i,trial,trend):
    """A signal is either scheduled or based solely on completed seconds."""
    if not trial.delay<=i<trial.delay+trial.duration:
        return False
    if trend or trial.guard=="none":
        return True
    close=ticks[i-1][3]
    if trial.guard=="chase":
        return close<=ticks[trial.delay-1][3]*1.01
    reference=ticks[i-11][3]
    return close>=reference*.99 if trial.guard=="fall" else close>reference


def fill(ticks,bars,trial,budget,market,trend):
    """Interleave purchases, marking and emergency exits. A low can only affect the next slice."""
    costs=Costs(slip=market.slip)
    if len(ticks)!=COUNT or len(bars)<45:
        raise ValueError("Missing candles")
    k=COUNT//60
    end=min(len(bars)-1,1440 if trend else 240)
    marks=np.zeros(COUNT+len(bars)-k)
    paid=received=quantity=held=avg=0.
    stop=False
    first=last=None
    exit_at=None
    for i,(op,_,low,close,quote,price,volume,buy) in enumerate(ticks):
        if stop:
            if trial.directional:
                volume=(quote-buy)/price
            sold=min(held,volume*market.participation)
            received+=sold*min(op,price,avg*.92)*costs.sell
            held-=sold
            if sold:
                exit_at=i
        elif can_buy(ticks,i,trial,trend):
            if trial.directional:
                volume=buy/price
            cap=budget*.5 if trial.split and i<trial.delay+60 else budget
            add=min((cap-paid)/costs.buy/price,volume*market.participation)
            if add*price>=MINIMUM:
                if first is None:
                    first=i
                last=i
                paid+=add*price*costs.buy
                held+=add
                quantity+=add
                avg=paid/costs.buy/quantity
        # Include the buy second's low conservatively. Never use a pre-buy low.
        if held and low<=avg*.92:
            stop=True
        marks[i]=received+held*close*costs.sell-paid
        if stop and held<1e-12:
            held=0.
            marks[i:]=received-paid
            break
    if held:
        steps=0
        closed_volume=0.
        for i in range(k,end):
            op,_,low,close,quote,price,volume,buy=bars[i]
            if trial.directional:
                volume=(quote-buy)/price
            idx=COUNT+i-k
            if stop or i>=end-30:
                wanted=held if stop else held/max(1,5-(i-(end-30)))
                if trial.staged and not stop:
                    if i%15==0:
                        closed_volume=math.fsum(b[4] for b in bars[i-15:i])
                    limit=VOLUME_SHARE*closed_volume/15/bars[i-1][3]
                    wanted,steps=tranche(held,limit,(end-i)*60_000,steps,30)
                sold=min(wanted,market.participation*volume)
                px=min(op,price,avg*.92) if stop else price
                received+=sold*px*costs.sell
                held-=sold
                if sold:
                    exit_at=i*60
            marks[idx]=received+held*close*costs.sell-paid
            if held<1e-12:
                held=0.
                marks[idx:]=received-paid
                break
            if low<=avg*.92:
                stop=True
    # Keep any unsold residual in the audit and give it zero terminal value.
    marks[COUNT+end-k:]=received-paid
    if paid>budget+1e-7 or held<0 or quantity<held:
        raise ValueError("Fill outside budget")
    reason="skip" if not quantity else "stop" if stop else "time"
    return marks,[first,last,exit_at,avg,quantity,paid,received,reason,held,received-paid]


def simulate(book,trend,trial,market,*,cooldown=False):
    cost=Costs(slip=market.slip)
    cash=peak=CAPITAL
    dd=0.
    days={}
    log=[]
    stopped={}
    for t,batch in book:
        day=utc(t)[:10]
        if day in days:
            raise ValueError("Multiple entry groups")
        curve=np.full(COUNT+len(batch[0][1])-COUNT//60,cash)
        spent=0.
        for o,bars,ticks in batch:
            weight=o.weight*.5 if cooldown and after_stop(t//DAY,stopped.get(o.pair)) else o.weight
            budget=min(o.capacity*cost.buy,guarded_budget(cash,weight,o.capacity,cost.buy))
            marks,record=fill(ticks,bars,trial,budget,market,t in trend)
            if record[7]=="stop":
                stopped[o.pair]=t//DAY
            curve+=marks
            spent+=record[5]
            log.append([utc(t),o.pair,int(t in trend),budget,*record])
        if spent>cash+1e-7:
            raise ValueError("Borrowed cash")
        high=np.maximum(peak,np.maximum.accumulate(curve))
        dd=max(dd,float(np.max(1-curve/high)))
        peak=float(high[-1])
        days[day]=float(curve[-1]/cash-1)
        cash=float(curve[-1])
    if not math.isclose(CAPITAL+math.fsum(r[-1] for r in log),cash,abs_tol=1e-6):
        raise ValueError("Ledger mismatch")
    ex3=math.prod(1+x for x in sorted(days.values())[:-3])-1
    return [sum(r[8]>0 for r in log),cash/CAPITAL-1,dd,ex3,sum(r[-2]>0 for r in log),
            math.fsum(r[9] for r in log)/math.fsum(r[3] for r in log)],days,log


def prepare():
    rows,bars,periods,trend=dataset("main")
    book=[]
    for t,batch in groups("guarded",rows,bars):
        g=[]
        for o,b in batch:
            ticks=load(o)
            try:
                reconcile(ticks,b)
            except ValueError as exc:
                raise ValueError(f"{o.pair} {utc(t)} {exc}") from exc
            g.append((o,b,ticks))
        book.append((t,g))
    print("Validated",sum(len(g) for _,g in book),"entry windows",flush=True)
    return book,trend,periods


def concentration(book,trend,periods):
    report=[]
    for market in MARKETS[:2]:
        for directional in (False,True):
            trial=Trial(10,60,directional)
            for period,left,right in periods:
                subset=[g for g in book if left<=g[0]<right]
                base,days,_=simulate(subset,trend,trial,market)
                best=sorted(days,key=days.get,reverse=True)[:3]
                reduced=[g for g in subset if utc(g[0])[:10] not in best]
                remaining,_,_=simulate(reduced,trend,trial,market)
                annual=lambda net:(1+net)**(365.2425*DAY/(right-left))-1
                report.append([market.label,"side" if directional else "total",period,
                               base[0],base[5],annual(base[1]),base[2],base[4],annual(remaining[1]),
                               remaining[2],remaining[4]," ".join(best)])
                print(market.label,directional,period,base[0],f"{annual(base[1]):+.2%}",
                      f"{annual(remaining[1]):+.2%}",base[4],flush=True)
    save_csv(OUT/"concentration.csv",
             "market volume period trades filled cagr dd unfinished cagr_without3 dd_without3 unfinished_without3 best_days",report)


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    book,trend,periods=prepare()
    result=[]
    daily=[]
    for market in MARKETS[:2]:
        for duration in (10,60):
            for delay in DELAYS:
                trial=Trial(delay,duration)
                for period,left,right in periods:
                    subset=[g for g in book if left<=g[0]<right]
                    stats,days,log=simulate(subset,trend,trial,market)
                    stats.insert(2,(1+stats[1])**(365.2425*DAY/(right-left))-1)
                    result.append([market.label,duration,delay,period,*stats])
                    if period=="full":
                        print(market.label,duration,delay,stats[0],*(f"{v:+.2%}" for v in stats[2:5]),
                              stats[5],f"{stats[6]:.1%}",flush=True)
                        daily.extend([market.label,duration,delay,d,r] for d,r in days.items())
                        save_csv(OUT/f"{market.label}_{duration}_{delay}.csv",
                                 "planned_utc pair trend budget first_s last_s sale_s avg qty paid received reason unsold pnl",log)
    save_csv(OUT/"summary.csv","market duration_s latency_s period trades net cagr dd ex3 unfinished filled",result)
    save_csv(OUT/"daily.csv","market duration_s latency_s date return",daily)
    concentration(book,trend,periods)


if __name__=="__main__":
    run()
