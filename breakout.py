"""Causal first-signal race between breakouts and the intraday reversal strategy."""
import csv
import math
from pathlib import Path

import numpy as np

from breadth import history, PERIODS
from engine import Costs
from exits import BASKETS, Order
from flow_screen import lag, trailing
from market import STEP, stamp, utc
from regime_test import entries, replay, FIRST, LAST, ORIGIN, OUT as PRIOR
from report import save_csv
from spot_archive import DAY

OUT=Path("reports/breakout")
RULES={"day":(96,1),"week":(7*96,1),"market":(96,3),"market_week":(7*96,3)}


def scan(a,lookback,origin=ORIGIN,first=FIRST):
    """Only take highs from before the breakout. Require a second close above the level."""
    op,hi,lo,cl,v,buy=a
    ratio=v/np.maximum(lag(trailing(v,96),1)/96,1.)
    qualifying=(ratio>=4)&(buy>.55*v)&(cl>op)
    times=np.arange(cl.shape[1])
    ready=(times>=max(lookback,(first-origin)//STEP))&(times%96<90)
    for t in np.flatnonzero(ready & qualifying.any(axis=0)):
        if t+2>=len(times):
            continue
        high=np.max(hi[:,t-lookback:t],axis=1)
        above=(cl[:,t]>high*1.0025)&(cl[:,t+1]>high)
        ids=np.flatnonzero(above&qualifying[:,t])
        if ids.size:
            yield int(t),ids,int(above.sum())


def batches(a,assets,events,minimum,origin=ORIGIN):
    result={}
    for t,ids,count in events:
        day=origin+t//96*DAY
        if count<minimum or day in result:
            continue
        result[day]=[]
        for j in ids:
            cap=min(.02*a[4,j,t+1]/15,.01*np.quantile(a[4,j,t-96:t],.25))
            if cap>=10 and np.isfinite(a[0,j,t+2]):
                result[day].append(Order(assets[j]+"USDT",origin+(t+2)*STEP,
                                         float(a[0,j,t+2]),float(cap),min(.20,.60/len(ids))))
    return result


def merge(reversals,momentum,breakouts):
    """Midnight trend has priority. Otherwise use the first entry; never look ahead for a quiet day."""
    merged=dict(reversals)
    used={}
    for day,batch in breakouts.items():
        if day in momentum or not batch:
            continue
        previous=reversals.get(day)
        if previous and previous[0].time<=batch[0].time:
            continue
        used[day]=batch
        merged[day]=batch
    return merged,used


def generate(name,a,assets,btc,origin=ORIGIN,first=FIRST,last=LAST):
    states,rev,mom=entries(a,assets,btc,origin,first,last)
    results={"original":(rev,{})}
    for width in (96,672):
        events=list(scan(a,width,origin,first))
        for rule,(length,minimum) in RULES.items():
            if width!=length:
                continue
            br=batches(a,assets,events,minimum,origin)
            results[rule]=merge(rev,mom,br)
    return results,mom


def screen(name,a,assets,btc,origin=ORIGIN,periods=PERIODS):
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    _,first,last=periods[-1]
    results,mom=generate(name,a,assets,btc,origin,first,last)
    summary=[]
    additions=[]
    baseline={}
    for rule,(rev,used) in results.items():
        save_csv(folder/(rule+".csv"),"pair planned_utc open capacity weight",
                 ([o.pair,utc(o.time),o.open,o.capacity,o.weight] for d in sorted(used) for o in used[d]))
        for period,left,right in periods:
            n=sum(left<=d<right for d in used)
            replaced=sum(left<=d<right and bool(results["original"][0].get(d)) for d in used)
            for case,costs,delay in (("normal",Costs(),0),("thin",Costs(slip=.002),0),("late",Costs(),1)):
                stats,log,days=replay(a,assets,rev,mom,left,right,costs,delay,origin=origin)
                if rule=="original":
                    baseline[period,case]=stats
                diff=stats[3]-baseline[period,case][3]
                summary.append([rule,case,period,n,replaced,*stats,diff])
                if case=="normal" and period=="full":
                    print(name,rule,n,replaced,*(f"{x:+.2%}" for x in stats[3:]),f"delta {diff:+.2%}",flush=True)
                    for pair,start,stop,kind,paid,pnl in log:
                        if stamp(start[:10]) in used:
                            additions.append([rule,pair,start,stop,paid,pnl])
    if name in BASKETS and first==FIRST:
        with (PRIOR/name/"summary.csv").open(encoding="utf-8") as file:
            expected=next(r for r in csv.DictReader(file) if r["strategy"]=="switch"
                          and r["period"]=="full" and r["case"]=="normal")
        if not math.isclose(float(expected["cagr"]),baseline["full","normal"][3],abs_tol=1e-10):
            raise ValueError("Reference changed")
    save_csv(folder/"summary.csv","rule case period break_days replaces trades days net cagr dd15m ex3 added_cagr",summary)
    save_csv(folder/"breaks.csv","rule pair entry exit paid pnl",additions)


if __name__=="__main__":
    for name,assets in BASKETS.items():
        panel=history(name)
        if name=="main":
            btc=panel[3,0]
        screen(name,panel,assets,btc)
