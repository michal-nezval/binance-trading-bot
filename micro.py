"""Paper-only 5-minute drop experiment with next-minute latency and limited fills."""
import argparse
from dataclasses import dataclass
from pathlib import Path
import math

import numpy as np

from engine import CAPITAL, Costs
from flow_screen import trailing
from market import stamp, utc
from micro_screen import features, first, past
from minute_spot import DEV, CHECK, START, SPLIT, END, MINUTE, load
from report import save_csv

OUT = Path("reports/minute")
PANELS = {"dev":(DEV,START,SPLIT), "recent":(DEV,SPLIT,END),
          "check":(CHECK,START,SPLIT),"check_recent":(CHECK,SPLIT,END)}


@dataclass(frozen=True)
class Case:
    drop: float = .05
    delay: int = 1
    share: float = .02
    slip: float = .0005
    stop: float = .08
    fraction: float = .35
    activity: float = 0.
    rolling: bool = False
    grid: int = 1


CASES = {"base":Case(),"thin":Case(share=.005,slip=.002),
         "late":Case(delay=3),"small":Case(drop=.01),"medium":Case(drop=.03),
         "busy":Case(drop=.03,activity=10),
         "busy_thin":Case(drop=.03,activity=10,share=.005,slip=.002),
         "busy_late":Case(drop=.03,activity=10,delay=3),
         "quarter":Case(rolling=True,grid=15,delay=15),
         "quarter_fast":Case(rolling=True,grid=15),
         "rolling":Case(rolling=True),
         "rolling_wait":Case(rolling=True,delay=15),
         "rolling_thin":Case(rolling=True,share=.005,slip=.002)}


def eligible_minutes(a,case):
    if case.rolling:
        # Last 15 complete minutes versus the preceding 24 hours, no overlap.
        volume = trailing(a[5:6],15)[0]
        typical = past(trailing(a[5:6],1440)[0],15)/96
        ratio = volume/np.maximum(typical,1)
        change = a[3]/past(a[3],60)-1
        four = a[3]/past(a[3],240)-1
        eligible = ((change<=-.08)|(four<=-.10)) & (ratio>=4)
        eligible &= (np.arange(len(change))+1)%case.grid==0
    else:
        ratio,_,_=features(a)
        change=a[3]/past(a[3],5)-1
        eligible = (change<=-case.drop)&(ratio>=4)
    if case.activity:
        before = past(a[6],5)
        eligible &= (before>0)&(a[6]>before*case.activity)
    # Require the entire two-hour window before 23:45 UTC. No overlapping
    # windows on one asset. Cooldown also applies to an unfilled signal.
    duration = 1+case.delay+120
    eligible &= np.arange(len(change))%1440+duration<=1425
    return eligible,change,ratio


def signals(a,case):
    eligible,change,ratio=eligible_minutes(a,case)
    return first(np.flatnonzero(eligible),121+case.delay),change,ratio


def execution(a,t,budget,case):
    """Values relative to cash at the start. Budget excludes unused cash."""
    entry = t+1+case.delay
    end = entry+120
    op,hi,lo,cl,base,v,trades,buy = a[:,entry:end]
    if len(op)!=120 or not np.isfinite(op).all():
        raise ValueError("Incomplete execution window")
    costs = Costs(slip=case.slip)
    # Limit order size using turnover observed ahead of time. Realized volume
    # in the entry minute constrains the simulated fill, never the signal.
    requested = min(budget/costs.buy,.05*np.median(a[5,t-60:t]),.02*a[5,entry-1])
    marks = np.zeros(120)
    if requested < 10 or base[0]<=0:
        return marks, (0.,0.,0.,0.,entry,"skip",0.)
    price = v[0]/base[0]
    qty = min(requested/price,case.share*base[0])
    paid = price*qty*costs.buy
    floor = price*(1-case.stop)
    inventory = qty
    proceeds = 0.
    reason = "time"
    marks[0] = inventory*cl[0]*costs.sell-paid
    # Act on a breach at the next minute. In the entry minute the sequence
    # of fills and the low is unknown, assume the adverse ordering.
    for i in range(1,120):
        if lo[i-1]<=floor:
            reason = "stop"
        if (reason=="stop" or i>=110) and base[i]>0:
            target = inventory if reason=="stop" else inventory/max(1,115-i)
            sold = min(target,case.share*base[i])
            sell = v[i]/base[i]
            if reason=="stop":
                sell = min(sell,floor,op[i])
            proceeds += sold*sell*costs.sell
            inventory -= sold
        marks[i] = proceeds+inventory*cl[i]*costs.sell-paid
        if inventory<1e-12:
            marks[i:] = proceeds-paid
            inventory = 0.
            break
    # Strict penalty for any remainder after the deadline.
    marks[-1] = proceeds-paid
    return marks, (requested,paid,qty,price,entry+i,reason,inventory)


def simulate(series,case,origin,*,preset=None):
    """Equal cash pools reset daily. Never reuse proceeds across assets within a day."""
    n = next(iter(series.values())).shape[1]
    if n%1440 or any(a.shape!=(8,n) for a in series.values()):
        raise ValueError("Expected synchronized pairs and full days")
    events = {}
    for symbol,a in series.items():
        times,change,ratio=signals(a,case) if preset is None else preset[symbol]
        if np.any(np.diff(times)<121+case.delay) or np.any(times%1440+121+case.delay>1425):
            raise ValueError("Overlapping trades or overnight exposure")
        for t in times.tolist():
            events.setdefault(t//1440,[]).append((t,symbol,change[t],ratio[t]))
    cash=peak=CAPITAL
    dd=0.
    daily=[]
    log=[]
    for day in range(n//1440):
        pool = dict.fromkeys(series,cash/len(series))
        curve = np.full(1440,cash)
        for t,symbol,move,ratio in sorted(events.get(day,[])):
            entry=t+1+case.delay
            budget=min(pool[symbol],cash*case.fraction)
            path,details = execution(series[symbol],t,budget,case)
            requested,paid,qty,buy,exit_at,reason,left = details
            if paid>budget+1e-8:
                raise ValueError("Cash limit breached")
            pool[symbol] += path[-1]
            k = entry%1440
            curve[k:k+120] += path
            curve[k+120:] += path[-1]
            log.append([symbol,utc(origin+t*MINUTE),move,ratio,utc(origin+entry*MINUTE),
                        utc(origin+exit_at*MINUTE),requested,paid,qty,buy,reason,left,path[-1]])
        cash = sum(pool.values())
        if not math.isclose(cash,curve[-1],abs_tol=1e-7):
            raise ValueError("Account mismatch")
        highs=np.maximum(peak,np.maximum.accumulate(curve))
        dd=max(dd,np.max(1-curve/highs))
        peak=highs[-1]
        daily.append(cash)
    if not math.isclose(cash,CAPITAL+math.fsum(r[-1] for r in log),abs_tol=1e-7):
        raise ValueError("Ledger mismatch")
    change=np.array(daily)/np.r_[CAPITAL,daily[:-1]]-1
    stats=[len(log),sum(r[7]>0 for r in log),np.count_nonzero(change),
           cash/CAPITAL-1,(cash/CAPITAL)**(365.2425/len(daily))-1,dd,
           np.prod(1+np.sort(change)[:-3])-1,sum(r[-2]>0 for r in log)]
    return stats,log,daily


def publish(panel,origin,experiments):
    folder = OUT/panel
    folder.mkdir(exist_ok=True,parents=True)
    stats=[]
    curves={}
    for label,(metrics,log,curve) in experiments:
        save_csv(folder/(label+".csv"),"asset signal_utc drop multiple entry_utc exit_utc requested paid qty vwap reason residual pnl",log)
        stats.append([label,*metrics])
        curves[label]=curve
        print(panel,label,*metrics[:3],*(f"{x:+.2%}" for x in metrics[3:7]),metrics[-1],flush=True)
    save_csv(folder/"summary.csv","case triggers fills active_days net cagr minute_dd ex3 unfinished",stats)
    save_csv(folder/"daily.csv","day_utc "+" ".join(curves),
             ([utc(origin+i*1440*MINUTE)[:10],*r] for i,r in enumerate(zip(*curves.values()))))


def run(panel):
    assets,start,end=PANELS[panel]
    series={a:load(a,start,end) for a in assets}
    origin=stamp(start+"-01")
    publish(panel,origin,((label,simulate(series,case,origin)) for label,case in CASES.items()))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("panel",choices=PANELS)
    run(p.parse_args().panel)
