"""Intraday rebound after broad market selling. Research only, UTC sessions."""
import csv
import math
from pathlib import Path

import numpy as np

from breadth import history
from exits import MARKETS, Order
from flow_screen import lag, trailing
from market import STEP, stamp, utc
from minute_spot import DEV, CHECK, EXCLUDED
from regime_minute import archive
from regime_test import FIRST, ORIGIN, OUT as REGIME
from report import save_csv
from risk_replay import FIELDS, OUT as PRIOR, replay
from rsi_size import groups
from rsi_split import compare, dataset
from spot_archive import ASSETS, DAY

OUT=Path("reports/selloff")
RULES=("fast","slow","buyers","both")
THRESHOLDS=(.03,.02)


def scan(a,cut,origin=ORIGIN,first=FIRST):
    """The shock must precede the confirmation candle. No prices after it select the pair."""
    cl,v=a[3:5]
    hourly=cl/lag(cl,4)-1
    ratio=v/np.maximum(1.,lag(trailing(v,96),1)/96)
    clock=np.arange(cl.shape[1])
    ready=(clock>=max(96,(first-origin)//STEP)) & (clock%96<90) & (clock+2<len(clock))
    falling=(hourly<=-cut).sum(axis=0)
    active=(ratio>=3).sum(axis=0)
    selected=np.flatnonzero(ready & (falling>=6) & (active>=4))
    for t in selected:
        day=origin+int(t//96)*DAY
        if day not in EXCLUDED:
            yield int(t),int(falling[t]),int(active[t])


def choose(a,t,ids,rule):
    if rule not in RULES:
        raise ValueError("Invalid rule")
    cl,v,buy=a[3:]
    valid=[j for j in ids if cl[j,t+1]>cl[j,t] and v[j,t+1]>0]
    if rule=="buyers":
        valid=[j for j in valid if buy[j,t+1]>.5*v[j,t+1]]
    ordered=sorted(valid,key=lambda j:cl[j,t+1]/cl[j,t],reverse=rule!="slow")
    return ordered if rule=="both" else ordered[:1]


def candidates(a,events,assets,rule,origin=ORIGIN):
    ids=[ASSETS.index(k) for k in assets]
    chosen={}
    for t,falling,active in events:
        day=origin+t//96*DAY
        if day in chosen:
            continue
        pick=choose(a,t,ids,rule)
        if not pick:
            continue
        orders=[]
        for j in pick:
            turnover=a[4,j,t-96:t]
            if not np.all(np.isfinite(turnover)):
                continue
            limit=min(.01*np.quantile(turnover,.25),.02*a[4,j,t+1]/15)
            if limit>=10:
                orders.append(Order(ASSETS[j]+"USDT",origin+(t+2)*STEP,float(a[0,j,t+2]),
                                    float(limit),min(.20,.60/len(pick))))
        if orders:
            chosen[day]=(orders,falling,active)
    return chosen


def race(base,blocked,choices):
    """Momentum selected at midnight has priority even when it cannot be filled."""
    original={t//DAY*DAY:t for t,_ in base}
    return {d:batch for d,(batch,_,_) in choices.items()
            if d not in blocked and (d not in original or batch[0].time<original[d])}


def merge(base,used,cache):
    extras=[(orders[0].time,[(o,cache[o.pair,o.time]) for o in orders]) for orders in used.values()]
    return sorted(extras+[(t,g) for t,g in base if t//DAY*DAY not in used])


def inputs():
    rows,bars,periods,trend=dataset("main")
    base=list(groups("guarded",rows,bars))
    with (REGIME/"main"/"signals.csv").open(encoding="utf-8") as file:
        blocked={stamp(r["date"]) for r in csv.DictReader(file) if r["leaders"]}
    return base,periods,trend,blocked


def run():
    base,periods,trend,blocked=inputs()
    original={t//DAY*DAY for t,_ in base}
    a=history("main")
    OUT.mkdir(exist_ok=True,parents=True)
    plans={"original":{}}
    observed={}
    evidence=[]
    for cut in THRESHOLDS:
        events=list(scan(a,cut))
        for label,assets in (("dev",DEV),("check",CHECK),("all",DEV+CHECK)):
            for rule in RULES:
                key=f"{label}_{round(100*cut)}_{rule}"
                choices=candidates(a,events,assets,rule)
                used=plans[key]=race(base,blocked,choices)
                for d,batch in used.items():
                    for o in batch:
                        observed[o.pair,o.time]=o
                        evidence.append([key,o.pair,utc(o.time),*choices[d][1:],o.open,o.capacity,o.weight,
                                         int(d in original)])
    save_csv(OUT/"signals.csv","rule pair planned_utc falling active open capacity weight replaced",evidence)
    print("New windows",len(observed),flush=True)
    cache={(o.pair,o.time):archive(o) for o in sorted(observed.values(),key=lambda o:(o.time,o.pair))}
    evaluate(OUT,plans,base,trend,periods,cache)


def evaluate(folder,plans,base,trend,periods,cache,*,combine=None):
    with (PRIOR/"main"/"summary.csv").open(encoding="utf-8") as file:
        ref={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="stopped"}
    original={t//DAY*DAY for t,_ in base}
    result,daily,log=[],{},[]
    for key,used in plans.items():
        book=(combine or merge)(base,used,cache)
        for market in MARKETS:
            for period,left,right in periods:
                stats,days,_,trades=replay(book,trend,"stopped",market,left,right,stagger=combine is not None)
                reference=ref[period,market.label]
                if key=="original" and any(not math.isclose(float(reference[k]),v,abs_tol=1e-10)
                                           for k,v in zip(FIELDS.split(),stats)):
                    raise ValueError("Reference changed")
                delta=stats[3]-float(reference["cagr"])
                n=sum(left<=d<right for d in used)
                replaced=sum(left<=d<right and d in original for d in used)
                result.append([key,market.label,period,n,replaced,*stats,delta])
                if period=="full":
                    daily["available" if key=="original" else key,market.label]=days
                    if market.label=="normal":
                        print(key,n,replaced,*(f"{v:+.2%}" for v in stats[3:6]),f"{delta:+.2%}",flush=True)
                        log.extend([key,*row] for row in trades if stamp(row[1][:10]) in used)
        field="overlap" if combine else "replaced"
        save_csv(folder/"summary.csv","rule market period signals "+field+" "+FIELDS+" added_cagr",result)
    save_csv(folder/"trades.csv","rule pair entry last_minute qty buy_vwap basis proceeds reason residual pnl",log)
    save_csv(folder/"paired.csv","rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             compare(periods,daily,tuple(plans)[1:]))


if __name__=="__main__":
    run()
