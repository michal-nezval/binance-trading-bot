"""Replay a live-sized basket using two lookback windows and the same risk limits."""
import argparse
import csv
import json
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

from breadth import history
from early import archive
from exits import BASKETS, MARKETS, SERIES, decode, Exit
from market import STEP
from minute_spot import DEV, CHECK
from regime_minute import orders
from report import save_csv, atomic
from risk_replay import FIELDS, OUT as PRIOR, replay
from rsi_size import groups
from rsi_split import compare
from shape_screen import OUT, NAMES, DAY, PERIODS
from technical_test import inputs, signal, minute_bars
from trend_shape import favor_weights

RULES=("weekly","recent","blend","agree","unique_week","unique_recent")
FOCUS=("weekly","favor","only_shared")
DAILY=Path("data/shape_daily")


def fetch_day(o):
    day=o.time//DAY*DAY
    _,left,right=PERIODS[-1]
    rows=archive((o.pair,day,True),assets=NAMES,start=left,end=right,root=DAILY)
    window=[]
    for r in rows:
        start,end=int(r[0]),int(r[6])
        if start>10**15:
            if start%1000 or end%1000!=999:
                raise ValueError("Unexpected microsecond boundary")
            start,end=start//1000,end//1000
        if o.time<=start<=day+DAY-STEP:
            r[0],r[6]=start,end
            window.append(r)
    data=decode(o,window)
    if not math.isclose(data[0][0],o.open,rel_tol=1e-8):
        raise ValueError("Daily archive and entry price disagree")
    atomic(SERIES/f"{o.pair}-{o.time}.json",json.dumps(window))


def combine(a,b,mode):
    """Allocate at most one aggregated slot per symbol. Never reassign a missing slot."""
    if mode not in RULES+FOCUS:
        raise ValueError("Invalid mode")
    one={o.pair:(o,x) for o,x in a}
    two={o.pair:(o,x) for o,x in b}
    if len(one)!=len(a) or len(two)!=len(b):
        raise ValueError("Duplicate position")
    for pair in one.keys() & two.keys():
        if one[pair][0]!=two[pair][0]:
            raise ValueError("Different sizing or price for identical signal")
    if mode=="weekly":
        return a
    if mode=="recent":
        return b
    if mode in FOCUS:
        # Only shift an existing weekly allocation toward a shared leader.
        # With no shared pair, the stricter variant holds cash.
        shared=one.keys() & two.keys()
        if not shared:
            return a if mode=="favor" else []
        if len(shared)==len(one):
            return a
        if len(a)!=2:
            raise ValueError("Expected at most two leaders")
        weights=favor_weights({o.pair:o.weight for o,x in a},shared)
        return [(replace(o,weight=weights[o.pair]),x)
                for o,x in a if mode=="favor" or o.pair in shared]
    result=[]
    for pair in sorted(one.keys() | two.keys()):
        o,x=one.get(pair,two.get(pair))
        shared=pair in one and pair in two
        if mode=="blend":
            result.append((o if shared else replace(o,weight=o.weight/2),x))
        elif ((mode=="agree" and shared) or
              (mode=="unique_week" and pair not in two) or
              (mode=="unique_recent" and pair not in one)):
            result.append((o,x))
    return result


def build(name,panel,variants=RULES):
    rows,bars,periods,_=inputs(name,panel)
    listed=orders(OUT/name/"weekly.csv")
    if [o for o,trend,_ in rows if trend]!=listed:
        raise ValueError("New weekly signals do not match reference")
    ref=dict(groups("guarded",rows,bars))
    extra=orders(OUT/name/"recent.csv")
    for o in extra:
        if (o.pair,o.time) not in bars:
            bars[o.pair,o.time]=minute_bars(o)
    recent=dict(groups("guarded",[(o,True,signal(panel,o)) for o in extra],bars))
    trend={o.time:Exit("day",hold=1440) for o in listed+extra}
    book={r:[] for r in variants}
    for t in sorted(ref.keys() | recent.keys()):
        for rule in variants:
            batch=combine(ref.get(t,[]),recent.get(t,[]),rule) if t in trend else ref[t]
            if batch:
                book[rule].append((t,batch))
    return book,periods,trend


def run(name,panel=None,*,prebuilt=None,variants=RULES):
    folder=OUT/name/"focus" if variants==FOCUS else OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    book,periods,trend=prebuilt if prebuilt is not None else build(name,panel,variants)
    with (PRIOR/name/"summary.csv").open(encoding="utf-8") as file:
        reference={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="stopped"}
    summary,daily,ledger=[],{},[]
    for market in MARKETS:
        for rule in variants:
            for period,left,right in periods:
                stats,days,decisions,trades=replay(book[rule],trend,"stopped",market,left,right)
                ref=reference[period,market.label]
                if rule=="weekly" and any(not math.isclose(float(ref[k]),v,abs_tol=1e-10)
                                          for k,v in zip(FIELDS.split(),stats)):
                    raise ValueError("Reference portfolio changed")
                summary.append([rule,market.label,period,*stats,stats[3]-float(ref["cagr"])])
                if period=="full":
                    daily["available" if rule=="weekly" else rule,market.label]=days
                    print(name,market.label,rule,*(f"{v:+.2%}" for v in stats[3:6]),flush=True)
                    if market.label=="normal":
                        ledger.extend([rule,*d,row[5],row[7],row[-1]]
                                      for d,row in zip(decisions,trades,strict=True))
    save_csv(folder/"minute.csv","rule market period "+FIELDS+" added_cagr",summary)
    save_csv(folder/"trades.csv","rule planned_utc pair trend weight after_stop basis reason pnl",ledger)
    save_csv(folder/"paired.csv","rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             compare(periods,daily,variants[1:]))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    parser.add_argument("--focus",action="store_true")
    args=parser.parse_args()
    if args.download:
        jobs={(o.pair,o.time):o for k in ("main","top") for o in orders(OUT/k/"recent.csv")
              if o.pair[:-4] not in DEV+CHECK and not (SERIES/f"{o.pair}-{o.time}.json").exists()}
        DAILY.mkdir(exist_ok=True,parents=True)
        SERIES.mkdir(exist_ok=True,parents=True)
        print("Missing daily archives",len(jobs),flush=True)
        with ThreadPoolExecutor(max_workers=2) as pool:
            for n,_ in enumerate(pool.map(fetch_day,jobs.values()),1):
                if n%10==0:
                    print(n,len(jobs),flush=True)
    panel=np.concatenate([history(n) for n in BASKETS],axis=1)
    for name in ("main","top"):
        run(name,panel,variants=FOCUS if args.focus else RULES)
