"""Use the first fifteen completed minutes after a reversal signal to time a purchase."""
import argparse
import csv
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

import numpy as np

import early
import rsi_2021
from breadth import history
from exits import BASKETS, START, END, MARKETS, Exit, bars_for, simulate
from market import STEP, stamp, utc
from minute_audit import MINUTE
from minute_spot import DEV, CHECK
from regime_minute import archive
from regime_test import ORIGIN, entries
from report import save_csv
from rsi_split import OUT as PRIOR, dataset
from rsi_size import groups
from spot_archive import ASSETS, DAY
from technicals import guarded_budget
from universe import signals, NAMES

OUT=Path("reports/reversal_timing")


def immediate(name):
    if name in ("main","top"):
        a=np.concatenate([history(n) for n in BASKETS],axis=1)
        _,rev,mom,_=signals(a,NAMES,ORIGIN,START,END,name,wait=0)
    elif name=="early":
        a=early.panel()
        _,rev,mom=entries(a,early.EARLY,a[3,0],early.ORIGIN,early.START,early.END,wait=0)
    elif name=="2021":
        a=history_2021()
        _,rev,mom=entries(a,ASSETS,a[3,0],rsi_2021.ORIGIN,rsi_2021.BEGIN,rsi_2021.FIRST,wait=0)
    else:
        raise ValueError(name)
    return {(o.pair,o.time+STEP):o for d,g in rev.items() if d not in mom for o in g}


def history_2021():
    from flow_screen import load_assets
    path=Path("data/flow_main.npy")
    return (np.load(path,allow_pickle=False)[:,:,:365*96] if path.exists()
            else load_assets(ASSETS,"2021-01","2022-01"))


def minutes(o,name,online=False):
    if name in ("early","2021"):
        src=rsi_2021.SOURCE if name=="2021" else {}
        raw=early.archive((o.pair,o.time//DAY*DAY,False),**src)
        return early.minutes(o,raw)[0]
    if o.pair[:-4] in DEV+CHECK:
        return archive(o)
    return bars_for(o,online)


def download():
    tasks={}
    for name in ("main","top"):
        before=immediate(name)
        with (OUT.parent/"universe"/name/"original.csv").open(encoding="utf-8") as file:
            from minute_audit import timestamp
            previous={(r["pair"],timestamp(r["planned_utc"])) for r in csv.DictReader(file) if r["trend"]=="0"}
        print(name,len(before),len(previous),len(set(before)^previous),flush=True)
        if set(before)!=previous:
            raise ValueError("Entry set depends on waiting bar")
        tasks.update({k:o for k,o in before.items() if o.pair[:-4] not in DEV+CHECK})
    print(len(tasks),"windows",flush=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i,_ in enumerate(pool.map(lambda o:minutes(o,"main",True),tasks.values()),1):
            if not i%20 or i==len(tasks):
                print(i,len(tasks),flush=True)


RULES=("original","immediate","green","buyers","both","fallback")
CONTROLS=("same_cap","later")


def delay(rule,bars):
    """A closed minute becomes usable at the next boundary, before network delay."""
    if rule not in RULES+CONTROLS:
        raise ValueError(rule)
    if rule in ("original","same_cap"):
        return 15
    if rule=="later":
        return 30
    if rule=="immediate":
        return 0
    for i,b in enumerate(bars[:15]):
        op,_,_,close,total,_,_,buy=b
        up=close>op
        buyers=buy>total*.5
        if total>0 and (up if rule=="green" else buyers if rule=="buyers" else up and buyers):
            return i+1
    return 15 if rule=="fallback" else None


def prepare(name):
    before=immediate(name)
    rows,bars,periods,trend=dataset(name)
    if set(before)!={(o.pair,o.time) for o,t,_ in rows if not t}:
        raise ValueError("Reversal eligibility changed")
    usual=list(groups("guarded",rows,bars))
    cache={}
    for t,batch in usual:
        if t in trend:
            continue
        for order,prior in batch:
            o=before[order.pair,t]
            full=minutes(o,name)
            if len(full)!=len(prior)+15 or not np.allclose(full[15:],prior,rtol=1e-8,atol=1e-9):
                raise ValueError(f"History mismatch {o.pair} {utc(t)}")
            cache[o.pair,t]=(replace(o,weight=order.weight),full)
    return usual,cache,periods,trend


def schedule(rule,usual,cache,trend):
    for t,batch in usual:
        if t in trend or rule=="original":
            yield t,batch
            continue
        staged=[]
        for order,_ in batch:
            o,data=cache[order.pair,t]
            offset=delay(rule,data)
            if offset is not None and (o.time%DAY+offset*MINUTE)<DAY-4*STEP:
                # Only a past quarter-hour sets the capacity. Never resize from
                # the completed waiting bar before it has actually closed.
                active=replace(o,time=o.time+offset*MINUTE,open=float(data[offset][0]))
                staged.append((active,data[offset:]))
        if staged:
            staged.sort(key=lambda g:g[0].time)
            yield staged[0][0].time,staged


def run(name,controls=False):
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    usual,cache,periods,trend=prepare(name)
    with (PRIOR/name/"sizes.csv").open(encoding="utf-8") as file:
        expected={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["rule"]=="guarded"}
    summary=[]
    daily=[]
    prefix="controls_" if controls else ""
    for rule in CONTROLS if controls else RULES:
        book=list(schedule(rule,usual,cache,trend))
        waits=[(o,delay(rule,data)) for o,data in cache.values()]
        eligible=[w for o,w in waits if w is not None and o.time%DAY+w*MINUTE<DAY-4*STEP]
        for market in MARKETS:
            for period,left,right in periods:
                subset=[g for g in book if left<=g[0]<right]
                row,log,days=simulate(subset,Exit("time"),market,overrides=trend,
                                      budget=guarded_budget,stagger=True)
                row[5]=(1+row[4])**(365.2425*DAY/(right-left))-1
                if rule=="original":
                    ref=expected[market.label,period]
                    for field,x in zip(("net","cagr","minute_dd","ex3"),row[4:8]):
                        if not math.isclose(x,float(ref[field]),abs_tol=1e-10):
                            raise ValueError(f"Baseline mismatch {field}")
                summary.append([rule,market.label,period,*row[2:]])
                if period=="full":
                    daily.extend([rule,market.label,d,x] for d,x in days.items())
                    if market.label=="normal":
                        save_csv(folder/(rule+".csv"),
                                 "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",log)
                    print(name,rule,market.label,len(eligible),round(np.mean(eligible),1),
                          *(f"{v:+.2%}" for v in row[5:8]),row[8],flush=True)
    save_csv(folder/(prefix+"summary.csv"),"rule market period trades days net cagr minute_dd ex3 unfinished",summary)
    save_csv(folder/(prefix+"daily.csv"),"rule market date return",daily)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    parser.add_argument("--controls",action="store_true")
    parser.add_argument("names",nargs="*")
    args=parser.parse_args()
    if args.download:
        download()
    for name in args.names:
        run(name,args.controls)
