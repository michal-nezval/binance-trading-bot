"""Causal monthly universe selection. No strategy profits enter the scores."""
import csv
from pathlib import Path

import numpy as np

from blind import plans
from exits import START,END
from market import STEP,utc
from regime_test import ORIGIN
from report import save_csv
from rotation_data import panel,POOL,NAMES
from spot_archive import ASSETS,DAY
from universe import windows

OUT=Path("reports/rotation")
RULES=("main","top","turnover","floor","trades","impact","combined","buffer")


def metrics(data,names):
    if data.shape!=(7,len(names),30*96) or len(set(names))!=len(names):
        raise ValueError("Expected 30 days and unique assets")
    block=data.reshape(7,len(names),30,96)
    valid=np.isfinite(block).all(axis=(0,1,3))
    if valid.sum()<27:
        raise ValueError("Insufficient complete trading days")
    x=block[:,:,valid,:].reshape(7,len(names),-1)
    op,hi,lo,cl,v,_,n=x
    turnover=np.median(v.reshape(len(names),-1,96).sum(-1),axis=1)
    floor=np.quantile(v,.25,axis=1)
    trades=np.median(n,axis=1)
    # Larger is better. Use a ratio of sums to include empty candles without
    # assigning an artificially good score to periods with zero activity.
    impact=v.sum(1)/np.maximum(((hi-lo)/op).sum(1),1e-12)
    if (floor<=0).any() or (trades<=0).any() or (hi<lo).any():
        raise ValueError("Invalid liquidity metrics")
    return {s:dict(turnover=float(turnover[i]),floor=float(floor[i]),trades=float(trades[i]),
                   impact=float(impact[i])) for i,s in enumerate(names)}


def ranked(values,rule):
    names=list(values)
    if rule in ("turnover","floor","trades","impact"):
        return sorted(names,key=lambda s:(-values[s][rule],s))
    if rule not in ("combined","buffer"):
        raise ValueError("Unknown rule")
    ranks={s:0 for s in names}
    for metric in ("floor","trades","impact"):
        for i,s in enumerate(ranked(values,metric)):
            ranks[s]+=i
    return sorted(names,key=lambda s:(ranks[s],-values[s]["turnover"],s))


def pick(values,rule,previous=()):
    if rule=="main":
        return ASSETS
    if rule=="top":
        values={a:values[a] for a in NAMES}
        rule="turnover"
    order=ranked(values,rule)
    retained=[s for s in order[:12] if s in previous] if rule=="buffer" else []
    return tuple(sorted((retained+[s for s in order if s not in retained])[:8]))


def check(rule,book,trend):
    with Path(f"reports/shape/{rule}/focus/trades.csv").open(encoding="utf-8") as file:
        ref={(r["planned_utc"],r["pair"],int(r["trend"])):float(r["weight"])
             for r in csv.DictReader(file) if r["rule"]=="favor"}
    actual={(utc(t),o.pair,int(t in trend)):o.weight for t,g in book.items() for o in g}
    if not ref or actual!=ref:
        raise ValueError(f"{rule} does not reproduce existing weights")


def generate(data):
    books={rule:({}, {}) for rule in RULES}
    previous={r:() for r in RULES}
    selections,stats=[],[]
    for begin,stop,k,h,_,valid in windows(data,POOL,ORIGIN,START,END):
        values=metrics(data[:,:,k-30*96:k],POOL)
        month=utc(begin)[:7]
        stats.extend([month,s,valid,*v.values()] for s,v in values.items())
        cache={}
        for rule,(book,trend) in books.items():
            assets=pick(values,rule,previous[rule])
            selections.extend([rule,month,s,int(s not in previous[rule])] for s in assets)
            previous[rule]=assets
            if assets not in cache:
                # Slice by symbol, never by ranking slot across different months.
                idx=[POOL.index(s) for s in assets]
                offset=k-31*96
                a=data[:6,idx,offset:h]
                batch,growth=plans(a,assets,data[3,POOL.index("BTC"),offset:h],
                                   begin-31*DAY,begin,stop)
                cache[assets]=batch["favor"],growth
            orders,policy=cache[assets]
            book.update(orders)
            trend.update(policy)
    for rule in ("main","top"):
        check(rule,*books[rule])
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"selection.csv","rule month asset added",selections)
    save_csv(OUT/"metrics.csv","month asset days turnover floor trades impact",stats)
    save_csv(OUT/"orders.csv","rule pair planned_utc open capacity weight trend",
             ([rule,o.pair,utc(t),o.open,o.capacity,o.weight,int(t in trend)]
              for rule,(book,trend) in books.items() for t,g in book.items() for o in g))
    return books


if __name__=="__main__":
    for key,(orders,trend) in generate(panel()).items():
        print(key,len(orders),sum(map(len,orders.values())),flush=True)
