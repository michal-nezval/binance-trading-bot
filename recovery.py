"""Re-run independent starts, including cash days and intraday mark-to-market losses."""
import argparse
import csv
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from engine import CAPITAL
from exits import Exit, MARKETS, simulate
from market import stamp, utc
from minute_audit import MINUTE
from report import save_csv
from rsi_size import groups
from rsi_split import OUT as RSI, dataset
from spot_archive import DAY, months
from technicals import guarded_budget

OUT=Path("reports/recovery")
VARIANTS=(Exit("unchanged",hold=1440),Exit("entry",hold=1440,keep=0.),
          Exit("half",hold=1440,keep=.5))
REPEAT=(Exit("smaller_first",hold=1440),Exit("rotate",hold=1440))


def starts(left,right):
    dates=[stamp(m+"-01") for m in months(utc(left)[:7],utc(right)[:7])]+[right]
    if dates[0]!=left or any(utc(d)[8:]!="01 00:00" for d in dates):
        raise ValueError("Expected complete months")
    return list(zip(dates,dates[12:]))


class Underwater:
    """Track complete time spans below the high water mark and the largest loss."""
    def __init__(self,capital=CAPITAL):
        self.peak=capital
        self.max_dd=0.
        self.deepest=None
        self.active=None
        self.episodes=[]

    def record(self,t,curve):
        if not len(curve) or not np.isfinite(curve).all():
            raise ValueError("Missing account valuation")
        # A zero-duration high is sufficient for a recovery. Zero-exposure
        # gaps between UTC sessions retain the previous closing cash.
        high=np.maximum(self.peak,np.maximum.accumulate(curve))
        low=curve<high
        flips=np.flatnonzero(low[1:]!=low[:-1])+1
        edges=[0,*map(int,flips),len(curve)]
        for i,j in zip(edges,edges[1:]):
            ts=t+(i+1)*MINUTE
            if not low[i]:
                if self.active is not None:
                    self.finish(ts,True)
                self.peak=float(curve[j-1])
                continue
            if self.active is None:
                # The last mark before this loss was at the high, including
                # any days where the account held only cash.
                self.active=[ts-MINUTE,self.peak,None,self.peak]
            idx=i+int(np.argmin(curve[i:j]))
            if curve[idx]<self.active[3]:
                self.active[2:]=[t+(idx+1)*MINUTE,float(curve[idx])]

    def finish(self,end,recovered):
        if self.active is None:
            return
        start,peak,bottom,trough=self.active
        dd=1-trough/peak
        episode=(start,bottom,end,peak,trough,dd,(end-start)/DAY,recovered)
        if dd>self.max_dd:
            self.max_dd=dd
            self.deepest=episode
        self.episodes.append(episode)
        self.active=None


def repeat_sizes(subset,trend,rotate):
    """Only yesterday's trend candidates can earn repeat status. A fresh start resets it."""
    previous={}
    for t,batch in subset:
        if t not in trend:
            yield t,batch
            continue
        chosen=[]
        for o,bars in batch:
            repeated=previous.get(o.pair)==t-DAY
            factor=(1.5 if rotate else 1.) if repeated else .5
            chosen.append((replace(o,weight=min(.60/len(batch),o.weight*factor)),bars))
            previous[o.pair]=t
        yield t,chosen


def replay(book,trend,variant,market,left,right):
    trace=Underwater()
    subset=[g for g in book if left<=g[0]<right]
    if variant in REPEAT:
        subset=list(repeat_sizes(subset,trend,variant.name=="rotate"))
    policy={t:variant for t,_ in subset if t in trend}
    row,log,days=simulate(subset,Exit("time"),market,overrides=policy,
                          record=trace.record,budget=guarded_budget)
    trace.finish(right,False)
    if not math.isclose(trace.max_dd,row[6],abs_tol=1e-10):
        raise ValueError("Drawdown mismatch")
    longest=max(trace.episodes,key=lambda r:r[6],default=None)
    return [row[2],row[4],(1+row[4])**(365.2425*DAY/(right-left))-1,
            row[6],row[7],row[8],longest[6] if longest else 0,
            int(longest[7]) if longest else 1,sum(x[7]=="giveback" for x in log)],trace,days,log


HEADER="trades net cagr minute_dd ex3 unfinished longest_days recovered early_sells"


def run(name,rolling,repeat=False):
    folder=(OUT/"repeat" if repeat else OUT)/name
    variants=REPEAT if repeat else VARIANTS
    folder.mkdir(exist_ok=True,parents=True)
    rows,bars,periods,trend=dataset(name)
    book=list(groups("guarded",rows,bars))
    with (RSI/name/"sizes.csv").open(encoding="utf-8") as file:
        original={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="guarded"}
    _,first,last=periods[-1]
    summary,returns,episodes=[],[],[]
    windows,overview=[],[]
    for market in MARKETS:
        for variant in variants:
            label=variant.name
            for period,left,right in periods:
                stats,trace,days,log=replay(book,trend,variant,market,left,right)
                if label=="unchanged":
                    ref=original[period,market.label]
                    for field,value in zip(HEADER.split()[:6],stats[:6]):
                        if not math.isclose(float(ref[field]),value,abs_tol=1e-10):
                            raise ValueError(f"Different baseline: {field}")
                summary.append([label,market.label,period,*stats])
                if period=="full":
                    print(name,market.label,label,*(f"{v:+.2%}" for v in stats[2:5]),
                          round(stats[6],1),stats[7],stats[8],flush=True)
                    episodes.extend([label,market.label,utc(a),utc(b),utc(c),p,l,d,w,int(r)]
                                    for a,b,c,p,l,d,w,r in trace.episodes)
                    returns.extend([label,market.label,d,x] for d,x in days.items())
                    if market.label=="normal":
                        save_csv(folder/f"{label}.csv",
                                 "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",log)
    save_csv(folder/"full.csv","exit market period "+HEADER,summary)
    save_csv(folder/"daily.csv","exit market day return",returns)
    save_csv(folder/"drawdowns.csv","exit market peak_utc trough_utc end_utc peak trough drawdown days recovered",episodes)
    if not rolling or not starts(first,last):
        return
    for market in MARKETS[:2]:
        for variant in variants:
            trial=[]
            for left,right in starts(first,last):
                stats,*_=replay(book,trend,variant,market,left,right)
                trial.append(stats)
                windows.append([variant.name,market.label,utc(left)[:10],utc(right)[:10],*stats])
            net=[s[1] for s in trial]
            stats=[len(net),sum(x<0 for x in net),sum(s[1]>=.30 and s[3]<=.20 for s in trial),
                   min(net),np.median(net),max(net),max(s[3] for s in trial)]
            overview.append([variant.name,market.label,*stats])
            print(name,market.label,variant.name,*stats[:3],*(f"{v:+.2%}" for v in stats[3:]),flush=True)
    save_csv(folder/"windows.csv","exit market start_utc end_exclusive_utc "+HEADER,windows)
    save_csv(folder/"rolling.csv","exit market windows losses target worst median best max_dd",overview)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("names",nargs="+",choices=("main","early","2021","top"))
    parser.add_argument("--rolling",action="store_true")
    parser.add_argument("--repeat",action="store_true")
    args=parser.parse_args()
    for name in args.names:
        run(name,args.rolling,args.repeat)
