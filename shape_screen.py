"""Compare trend rankings on three fixed baskets and a monthly turnover portfolio."""
import csv
import math
from pathlib import Path

import numpy as np

from breadth import history, PERIODS
from engine import Costs
from exits import BASKETS, Order, START, END
from market import STEP, utc
from regime_test import ORIGIN, entries, replay, OUT as PRIOR
from report import save_csv
from spot_archive import DAY
from trend_shape import RULES, scores, select
from universe import signals, NAMES, OUT as UNIVERSE

OUT=Path("reports/shape")


def values_at(a,assets,pool,k):
    if k<8*96 or k%96:
        raise ValueError("Expected complete history up to midnight")
    values={}
    for symbol in pool:
        closes=a[3,assets.index(symbol),k-1-7*96:k:96]
        if not np.isfinite(closes).all():
            return None
        values[symbol]=scores(closes)
    return values


def make_orders(a,assets,picks,d,k):
    out=[]
    for symbol in picks:
        j=assets.index(symbol)
        if not np.isfinite(a[4,j,k]):
            continue
        limit=min(.01*np.quantile(a[4,j,k-96:k],.25),.02*a[4,j,k]/15)
        if limit>=10:
            out.append(Order(symbol+"USDT",d+STEP,float(a[0,j,k+1]),float(limit),.20))
    return out


def screen(name,a,assets,btc):
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    if name=="top":
        selection,rev,mom,_=signals(a,assets,ORIGIN,START,END,name)
        pools={}
        for month,_,symbol,*_ in selection:
            pools.setdefault(month,[]).append(symbol)
        with (UNIVERSE/"screen.csv").open(encoding="utf-8") as file:
            ref=next(r for r in csv.DictReader(file) if r["portfolio"]=="top" and
                     r["rule"]=="original" and r["period"]=="full")
    else:
        _,rev,mom=entries(a,assets,btc)
        with (PRIOR/name/"summary.csv").open(encoding="utf-8") as file:
            ref=next(r for r in csv.DictReader(file) if r["strategy"]=="switch" and
                     r["period"]=="full" and r["case"]=="normal")
    variants={rule:{} for rule in RULES}
    measurements=[]
    for d,baseline in mom.items():
        k=(d-ORIGIN)//STEP
        pool=pools[utc(d)[:7]] if name=="top" else assets
        values=values_at(a,assets,pool,k)
        if values is None:
            for v in variants.values():
                v[d]=baseline
            continue
        measurements.extend([utc(d)[:10],asset,*(s[r] for r in RULES)] for asset,s in values.items())
        for rule,days in variants.items():
            days[d]=make_orders(a,assets,select(values,rule),d,k)
        if variants["weekly"][d]!=baseline:
            raise ValueError("Mismatch in selection or cap")
    save_csv(folder/"metrics.csv","day asset "+" ".join(RULES),measurements)
    summary=[]
    for rule,days in variants.items():
        save_csv(folder/(rule+".csv"),"pair planned_utc open capacity weight",
                 ([o.pair,utc(o.time),o.open,o.capacity,o.weight] for g in days.values() for o in g))
        for period,left,right in PERIODS:
            changed=sum(left<=d<right and set(group)!=set(mom[d]) for d,group in days.items())
            for case,cost in (("normal",Costs()),("slip",Costs(slip=.002))):
                stats,_,_=replay(a,assets,rev,days,left,right,cost,origin=ORIGIN)
                summary.append([rule,case,period,changed,*stats])
                if period=="full" and case=="normal":
                    if rule=="weekly" and not math.isclose(stats[3],float(ref["cagr"]),abs_tol=1e-10):
                        raise ValueError("Baseline CAGR mismatch")
                    print(name,rule,changed,*(f"{x:+.2%}" for x in stats[3:]),flush=True)
    save_csv(folder/"screen.csv","rule case period changed_days trades days net cagr dd15m ex3",summary)


if __name__=="__main__":
    panels=[history(name) for name in BASKETS]
    for (name,assets),a in zip(BASKETS.items(),panels):
        screen(name,a,assets,panels[0][3,0])
    screen("top",np.concatenate(panels,axis=1),NAMES,panels[0][3,0])
