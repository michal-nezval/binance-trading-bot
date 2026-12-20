"""Use yesterday's realized intraday drawdown as a stand-alone sizing warning."""
import csv
import math
from functools import lru_cache
from dataclasses import replace

import numpy as np

import rsi_2021 as old
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate,schedule
from december_check import prices,book,WARM,BOUNDARY,END
from exits import MARKETS
from market import STEP,stamp
from premium_combined import paired
from regime_test import FIRST,SPLIT,LAST,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from rotation_run import load
from selloff_2021 import prepare
from selloff_replay import OUT
from spot_archive import DAY,ASSETS
from strength_plan import generate
from btc_lead_delay import calendar

EVENT="2024-04-13"


def drawdown(high,low):
    """Only a high from a strictly earlier completed quarter can precede a low."""
    if len(high)!=96 or len(low)!=96:
        raise ValueError("Expected yesterday's 96 quarters")
    if not np.isfinite(high).all() or not np.isfinite(low).all():
        return None
    if np.any((low<=0)|(high<low)):
        raise ValueError("Invalid daily range")
    return float(np.max(1-low[1:]/np.maximum.accumulate(high[:-1])))


def warnings(plan,data,names,origin):
    @lru_cache(maxsize=None)
    def prior(day,pair):
        i=(day*DAY-origin)//STEP
        if i<96:
            raise ValueError("Incomplete lookback")
        return drawdown(*data[1:3,names.index(pair[:-4]),i-96:i])
    return {(t//DAY,o.pair):prior(t//DAY,o.pair)
            for groups in plan for t,batch,_ in groups for o in batch}


def cases(measure=warnings):
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    plan=list(schedule(base,evening,True))
    risks=measure(plan,data,POOL,ORIGIN)
    for label,left in (("full",FIRST),("recent",SPLIT)):
        yield label,left,LAST,plan,trend,bars,risks
    base,trend,bars,evening,_,left,right=prepare(True)
    data=np.load("data/flow_main.npy",mmap_mode="r")[:6,:,:365*96]
    plan=list(schedule(base,evening,True))
    yield "2021",left,right,plan,trend,bars,measure(plan,data,ASSETS,old.ORIGIN)
    data=prices(False)
    bars,evening={},[]
    for t,((o,series),) in book(data,False):
        bars[o.pair,t]=series
        evening.append(o)
    plan=list(schedule({},evening,True))
    yield "december",BOUNDARY,END,plan,{},bars,measure(plan,data,ASSETS,WARM)


def references():
    with (OUT.parent/"combined.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):float(r["net"]) for r in csv.DictReader(file) if r["rule"]=="original"}
    with (OUT/"extensions.csv").open(encoding="utf-8") as file:
        refs.update({(r["period"],r["market"]):float(r["net"]) for r in csv.DictReader(file) if r["rule"]=="original"})
    return refs


def run():
    refs=references()
    summaries,log=[],[]
    for label,left,right,plan,trend,bars,risks in cases():
        trim={k for k,x in risks.items() if x is not None and x>=.08-1e-12 and left<=k[0]*DAY<right}
        for mode in MARKETS[:2]:
            before,after=[],[]
            a,_=evaluate(plan,trend,bars,mode,left,right=right,parts=before)
            if not math.isclose(a[3],refs[label,mode.label],abs_tol=1e-9):
                raise ValueError("Original account changed")
            b,_=evaluate(plan,trend,bars,mode,left,right=right,parts=after,trim_days=trim)
            inc,robust=paired(before,after)
            ex_event=paired([r for r in before if r[0]!=EVENT],[r for r in after if r[0]!=EVENT])[0]
            if b[9] or b[10] or not math.isclose(1+inc,(1+b[3])/(1+a[3]),abs_tol=1e-10):
                raise ValueError("Incomplete daily ledger")
            first,last=calendar(before),calendar(after)
            for day in sorted(first.keys()|last.keys()):
                number=stamp(day)//DAY
                pairs=" ".join(sorted(pair for d,pair in trim if d==number))
                log.append([label,mode.label,day,pairs,first.get(day,0.),last.get(day,0.)])
            summaries.append([label,mode.label,len(trim),*a[:6],*b[:6],inc,robust,ex_event])
            print(label,mode.label,len(trim),b[0],b[1],*(f"{v:+.3%}" for v in
                  (b[3],b[5],inc,robust,ex_event)),flush=True)
    save_csv(OUT/"risk.csv","period market flagged_pairs old_active old_wins old_losses old_net old_cagr "
             "old_dd active wins losses net cagr dd relative ex3 excluding_20240413",summaries)
    save_csv(OUT/"risk_days.csv","period market day flagged_pairs original revised",log)


if __name__=="__main__":
    run()
