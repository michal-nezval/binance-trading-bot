"""Reconstitute eight-pair portfolios every month using past turnover only."""
import argparse
import csv
import math
from pathlib import Path

import numpy as np

from breadth import history, qualify, filtered, PERIODS
from exits import BASKETS, START, END, SERIES, bars_for
from market import STEP, stamp, utc
from minute_spot import DEV, CHECK
from regime_minute import orders
from regime_test import ORIGIN, FIRST, LAST, entries, replay, OUT as PRIOR
from report import save_csv
from spot_archive import DAY, following, months

OUT=Path("reports/universe")
NAMES=sum(BASKETS.values(),())
RANKS={"top":(0,8),"middle":(8,16),"bottom":(16,24),"all":(0,24)}


def rank(assets,volume):
    """Median daily quote turnover. Discard incomplete days for all pairs."""
    if volume.shape!=(len(assets),30*96) or len(assets)!=len(set(assets)):
        raise ValueError("Invalid 30-day ranking panel")
    daily=volume.reshape(len(assets),30,96).sum(axis=2)
    if (daily<0).any():
        raise ValueError("Negative turnover")
    valid=np.isfinite(daily).all(axis=0)
    if valid.sum()<27:
        raise ValueError("Too many gaps before portfolio selection")
    medians=np.median(daily[:,valid],axis=1)
    if not (medians>0).all():
        raise ValueError("Illiquid pair in selection")
    return sorted(zip(assets,medians),key=lambda r:(-r[1],r[0])),int(valid.sum())


def windows(data,assets,origin,start,end):
    for month in months(start,end):
        begin=stamp(month+"-01")
        stop=stamp(following(month)+"-01")
        k=(begin-origin)//STEP
        h=(stop-origin)//STEP
        if k<31*96 or h>data.shape[-1]:
            raise ValueError("Incomplete price panel")
        ranking,valid=rank(assets,data[4,:,k-30*96:k])
        yield begin,stop,k,h,ranking,valid


def signals(data,assets,origin,start,end,portfolio,*,wait=1):
    reversals={}
    original={}
    volume={}
    selection=[]
    for begin,stop,k,h,ranking,valid in windows(data,assets,origin,start,end):
        if portfolio in RANKS:
            i,j=RANKS[portfolio]
            chosen=tuple(sorted(a for a,_ in ranking[i:j]))
            if len(chosen)!=j-i:
                raise ValueError("Not enough candidates")
        else:
            chosen=BASKETS[portfolio]
        selection.extend([utc(begin)[:7],i,a,v,valid] for i,(a,v) in enumerate(ranking,1) if a in chosen)
        # Carry each selected symbol's own history across the month boundary.
        # Never compute returns between adjacent occupants of a ranking slot.
        idx=[assets.index(a) for a in chosen]
        offset=k-31*96
        panel=data[:,idx,offset:h]
        btc=data[3,assets.index("BTC"),offset:h]
        left=begin-31*DAY
        states,rev,mom=entries(panel,chosen,btc,left,begin,stop,wait=wait)
        allowed,_=qualify(panel,chosen,left,states)
        reversals.update(rev)
        original.update(mom)
        volume.update(filtered(mom,allowed["volume"]))
    return selection,reversals,original,volume


def screen():
    data=np.concatenate([history(n) for n in BASKETS],axis=1)
    results=[]
    for portfolio in ("main",*RANKS):
        folder=OUT/portfolio
        folder.mkdir(exist_ok=True,parents=True)
        selection,rev,mom,volume=signals(data,NAMES,ORIGIN,START,END,portfolio)
        save_csv(folder/"selection.csv","month rank asset median_usdt complete_days",selection)
        if portfolio=="main" and [o for g in mom.values() for o in g]!=orders(PRIOR/"main"/"orders.csv"):
            raise ValueError("Month boundaries changed the reference orders")
        for label,trend in (("original",mom),("volume",volume),("base",{})):
            chosen={**rev,**trend}
            weekly=[(d,o) for d in sorted(chosen) for o in chosen[d]]
            save_csv(folder/f"{label}.csv","pair planned_utc open capacity weight trend",
                     ([o.pair,utc(o.time),o.open,o.capacity,o.weight,int(d in trend)] for d,o in weekly))
            for period,left,right in PERIODS:
                stats,_,_=replay(data,NAMES,rev,trend,left,right)
                results.append([portfolio,label,period,*stats])
            missing=[o for d,o in weekly if o.pair[:-4] not in DEV+CHECK and
                     not (SERIES/f"{o.pair}-{o.time}.json").exists()]
            print(portfolio,label,len(weekly),len(missing),"missing",
                  *(f"{r[6]:+.2%}" for r in results[-3:]),f"DD {stats[4]:.2%}",
                  f"ex3 {stats[5]:+.2%}",flush=True)
    with (PRIOR/"main"/"summary.csv").open(encoding="utf-8") as f:
        check=next(r for r in csv.DictReader(f) if r["period"]=="full" and
                   r["strategy"]=="switch" and r["case"]=="normal")
    if not math.isclose(results[2][6],float(check["cagr"]),abs_tol=1e-10):
        raise ValueError("Failed to reproduce the static account")
    save_csv(OUT/"screen.csv","portfolio rule period trades days net cagr dd15m ex3",results)


def download_top():
    from concurrent.futures import ThreadPoolExecutor
    files=[OUT/"top"/(rule+".csv") for rule in ("base","original","volume")]
    jobs={(o.pair,o.time):o for path in files for o in orders(path)
          if o.pair[:-4] not in DEV+CHECK and not (SERIES/f"{o.pair}-{o.time}.json").exists()}
    SERIES.mkdir(exist_ok=True,parents=True)
    print(len(jobs),"missing minute series",flush=True)
    def download(o):
        bars_for(o,True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i,_ in enumerate(pool.map(download,jobs.values()),1):
            if not i%20 or i==len(jobs):
                print(i,len(jobs),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    if parser.parse_args().download:
        download_top()
    else:
        screen()
