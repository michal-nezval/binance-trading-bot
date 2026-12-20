"""Compare trend sizing rules on identical signals with 30 minute staged exits."""
import csv
import math
from dataclasses import replace

import numpy as np

from breadth import PERIODS
from exits import Exit, MARKETS
from market import STEP,utc
from regime_test import ORIGIN
from report import save_csv
from risk_replay import FIELDS,replay
from rotation_data import panel,POOL
from rotation_run import load
from rsi_split import compare
from staging_replay import inputs,OUT as PRIOR

OUT=PRIOR.parent/"volatility"
RULES=("available","larger","calm","active","defensive")


def ratio(closes):
    """Weekly RMS log return relative to the preceding three weeks at the same frequency."""
    if len(closes)!=28*96+1:
        raise ValueError("Expected 28 days of 15-minute returns")
    if not np.all(np.isfinite(closes)) or np.min(closes)<=0:
        return None
    squared=np.diff(np.log(closes))**2
    base=squared[:-7*96].mean()
    return math.sqrt(squared[-7*96:].mean()/base) if base>0 else None


def size(rule,weight,count,x):
    if rule not in RULES or count<1 or not 0<weight<=.35 or weight*count>.60000001:
        raise ValueError("Invalid sizing rule or slot")
    if rule=="larger" or (x is not None and
                          ((rule=="calm" and x<1) or (rule=="active" and x>=1))):
        return min(.60/count,.35,weight*1.5)
    if x is not None and rule=="defensive" and x>1:
        return weight*max(.5,1/x)
    return weight


def adjusted(orders,trend,rule,data,assets=POOL,origin=ORIGIN):
    for t,batch in orders.items():
        for o in batch:
            w=o.weight
            x=None
            if t in trend:
                # The signal is at midnight, one candle before the scheduled order.
                k=(t-STEP-origin)//STEP
                if k<28*96+1 or k>data.shape[-1]:
                    raise ValueError("Missing signal history")
                x=ratio(data[3,assets.index(o.pair[:-4]),k-28*96-1:k])
                w=size(rule,w,len(batch),x)
            yield o,x,w


def run():
    modes=inputs()
    data=panel()
    bars=load(modes,data,False)
    with (PRIOR/"summary.csv").open(encoding="utf-8") as file:
        ref={(r["basket"],r["market"],r["period"]):r for r in csv.DictReader(file) if r["mode"]=="early"}
    OUT.mkdir(exist_ok=True,parents=True)
    results,paired,audit=[],[],[]
    for name,(orders,trend) in modes.items():
        override={t:Exit("day",hold=1440,lead=30) for t in trend}
        daily={}
        for rule in RULES:
            planned={}
            for o,x,w in adjusted(orders,trend,rule,data):
                t=o.time
                planned.setdefault(t,[]).append(replace(o,weight=w))
                audit.append([name,rule,utc(t),o.pair,int(t in trend),x,o.weight,w])
            book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in planned.items()]
            for market in MARKETS:
                for period,left,right in PERIODS:
                    if period=="development" or (period=="recent" and market.label=="late"):
                        continue
                    stats,days,_,_=replay(book,override,"stopped",market,left,right,
                                         reversal=Exit("time",lead=30))
                    if rule=="available" and any(not math.isclose(x,float(ref[name,market.label,period][k]),
                                                                  abs_tol=1e-10)
                                                for k,x in zip(FIELDS.split(),stats,strict=True)):
                        raise ValueError("Reference account changed")
                    results.append([name,rule,market.label,period,*stats])
                    if period=="full":
                        daily[rule,market.label]=days
                        print(name,rule,market.label,*(f"{v:+.2%}" for v in stats[3:5]),stats[6],flush=True)
        paired.extend([name,*r] for r in compare(PERIODS,daily,RULES[1:]))
    save_csv(OUT/"summary.csv","basket rule market period "+FIELDS,results)
    save_csv(OUT/"paired.csv","basket rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",paired)
    save_csv(OUT/"decisions.csv","basket rule planned_utc pair trend ratio previous weight",audit)


if __name__=="__main__":
    run()
