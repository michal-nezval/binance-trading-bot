"""Causal race between account 11 and an extra intraday trading opportunity."""
import csv
import math
from pathlib import Path

import numpy as np

from blind import reconcile
from breadth import PERIODS
from exits import MARKETS,Order,Exit
from market import STEP,utc,stamp
from minute_spot import DEV,CHECK,EXCLUDED,MINUTE
from regime_minute import month
from regime_test import FIRST,LAST,ORIGIN
from report import save_csv
from risk_replay import FIELDS,replay
from rotation_data import panel,POOL
from rotation_run import load
from spot_archive import DAY
from strength_plan import generate,OUT as REFERENCE

OUT=Path("reports/frequency")
PAIRS=DEV+CHECK
RULES=("original","leader","laggard","dip2","dip3","dip4")


def pick(a,k,rule,slot=78):
    """k is the index of the first bar of the UTC day. Return the decision boundary."""
    if rule in ("leader","laggard"):
        # Default 19:30 decision after 16 completed bars, followed by one waiting bar.
        if not isinstance(slot,int) or not 0<=slot<=90:
            raise ValueError("Invalid daily decision time")
        stop=k+slot
        moves=a[3,:,stop-1]/a[3,:,stop-17]-1
        return stop,int(np.argmax(moves) if rule=="leader" else np.argmin(moves))
    if rule not in ("dip2","dip3","dip4"):
        raise ValueError(rule)
    # First completed hour dropping at least 2/3/4%, with volume twice its prior 24h mean.
    # Evaluate every 15m. The first possible order is 01:15 UTC.
    index=np.arange(k+3,k+90)
    close=a[3]
    returns=close[:,index]/close[:,index-4]-1
    volume=a[4,:,k-93:k+90]
    total=np.cumsum(np.pad(volume,((0,0),(1,0))),axis=1)
    typical=(total[:,96:-1]-total[:,:-97])/96
    ok=(returns<=-int(rule[-1])*.01)&(volume[:,96:]>=2*typical)&(typical>0)
    when=np.flatnonzero(ok.any(axis=0))
    if not len(when):
        return None
    i=when[0]
    j=np.argmin(np.where(ok[:,i],returns[:,i],np.inf))
    return int(index[i]+1),int(j)


def extra_orders(data,rule,assets=PAIRS,*,slot=78):
    a=data[:6,[POOL.index(x) for x in assets]]
    for day in range(FIRST,LAST,DAY):
        if day in EXCLUDED:
            continue
        k=(day-ORIGIN)//STEP
        decision=pick(a,k,rule,slot)
        if decision is None:
            continue
        stop,j=decision
        # Historical gaps before the signal cannot create synthetic liquidity.
        prev=a[4,j,stop-96:stop]
        if not np.isfinite(prev).all():
            continue
        entry=stop+1
        cap=min(.01*np.quantile(prev,.25),.02*a[4,j,stop]/15)
        if cap>=10:
            yield Order(assets[j]+"USDT",ORIGIN+entry*STEP,float(a[0,j,entry]),float(cap),.10)


def merge(base,extra):
    # Both kinds of order are armed 15 minutes before entry. Ties go to the base account.
    chosen={t//DAY:(t,g) for t,g in base.items()}
    if len(chosen)!=len(base):
        raise ValueError("Multiple baseline signals per day")
    added=set()
    for o in extra:
        day=o.time//DAY
        if day not in chosen or o.time<chosen[day][0]:
            if day in chosen:
                added.discard(chosen[day][0])
            added.add(o.time)
            chosen[day]=(o.time,[o])
    return dict(sorted(chosen.values())),added


def window(o,data,*,origin=ORIGIN):
    asset=o.pair[:-4]
    m=utc(o.time)[:7]
    left=(o.time-stamp(m+"-01"))//MINUTE
    count=(DAY-STEP-o.time%DAY)//MINUTE+1
    raw=month(asset,m)[left:left+count]
    if len(raw)!=count or not np.isfinite(raw).all():
        raise ValueError("Missing daily minute data")
    op,hi,lo,cl,base,quote,_,buy=raw.T
    vwap=np.divide(quote,base,out=op.copy(),where=base>0)
    bars=np.column_stack((op,hi,lo,cl,quote,vwap,base,buy))
    start=(o.time-origin)//STEP
    if start<0 or (o.time-origin)%STEP:
        raise ValueError("Invalid daily grid origin")
    reconcile(bars,data[:6,POOL.index(asset),start:start+(count-1)//15])
    return bars


def run():
    a=panel()
    base,trend=generate(a)["main","both"]
    bars=load({"main":(base,trend)},a,False)
    cases={"original":(base,set())}
    for rule in RULES[1:]:
        cases[rule]=merge(base,extra_orders(a,rule))
    unique={(o.pair,t):o for orders,added in cases.values() for t in added for o in orders[t]}
    print("New minute windows",len(unique),flush=True)
    for key,o in sorted(unique.items(),key=lambda x:x[0][1]):
        bars[key]=window(o,a)
    with (REFERENCE/"summary.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["period"]):r for r in csv.DictReader(file)
             if r["basket"]=="main" and r["rule"]=="both"}
    rows,ledger=[],[]
    for rule,(orders,added) in cases.items():
        if set(added)&set(trend):
            raise ValueError("Cannot replace a midnight signal")
        book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
        for market in MARKETS[:2]:
            for label,left,right in PERIODS[1:]:
                stats,days,decisions,trades=replay(book,trend,"stopped",market,left,right,
                                                   reversal=Exit("time",lead=30))
                if rule=="original" and any(not math.isclose(x,float(ref[market.label,label][k]),abs_tol=1e-10)
                                            for k,x in zip(FIELDS.split(),stats,strict=True)):
                    raise ValueError("Baseline mismatch")
                extra={utc(t) for t in added if left<=t<right}
                extra_days={t[:10] for t in extra}
                net=math.prod(1+x for d,x in days.items() if d in extra_days)-1
                active={d[0][:10] for d,r in zip(decisions,trades,strict=True) if r[3]>0}
                missed=sum(left<=t<right and t not in orders for t in base)
                rows.append([rule,market.label,label,*stats,len(active),len(active&extra_days),missed,net])
                if label=="full":
                    ledger.extend([rule,market.label,d[0],r[0],int(d[0] in extra),r[3],r[5],r[7],r[-1]]
                                  for d,r in zip(decisions,trades,strict=True))
                    print(rule,market.label,len(active),missed,
                          *(f"{v:+.2%}" for v in (stats[3],stats[4],net)),flush=True)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"summary.csv","rule market period "+FIELDS+
             " active_days extra_days displaced extra_compounded",rows)
    save_csv(OUT/"trades.csv","rule market planned_utc pair extra qty paid reason pnl",ledger)


if __name__=="__main__":
    run()
