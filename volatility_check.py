"""Re-run the size change without the strongest month and in earlier market cycles."""
import csv
import math
from dataclasses import replace

import numpy as np

import early
import rsi_2021
from exits import Exit,MARKETS
from market import stamp,utc
from regime_test import FIRST,LAST,ORIGIN
from report import save_csv
from risk_replay import FIELDS,replay
from rotation_data import panel,POOL
from rotation_run import load
from rsi_split import dataset
from shape_screen import OUT as SHAPE
from spot_archive import ASSETS
from staging_replay import inputs
from volatility_size import adjusted, OUT


def verify(label,orders,trend,bars,data,assets,origin,left,right):
    overrides={t:Exit("day",hold=1440,lead=30) for t in trend}
    for rule in ("available","larger","active"):
        planned={}
        for o,_,w in adjusted(orders,trend,rule,data,assets,origin):
            planned.setdefault(o.time,[]).append((replace(o,weight=w),bars[o.pair,o.time]))
        for market in MARKETS[:2]:
            stats,*_=replay(list(planned.items()),overrides,"stopped",market,left,right,
                            reversal=Exit("time",lead=30))
            print(label,rule,market.label,*(f"{x:+.2%}" for x in stats[2:5]),flush=True)
            yield [label,rule,market.label,*stats]


def past(name):
    rows,bars,periods,trend=dataset(name)
    _,left,right=periods[-1]
    with (SHAPE/name/"focus"/"trades.csv").open(encoding="utf-8") as file:
        weights={(r["planned_utc"],r["pair"]):float(r["weight"]) for r in csv.DictReader(file)
                 if r["rule"]=="favor"}
    orders={}
    for o,_,ind in rows:
        if ind is not None:
            w=weights.pop((utc(o.time),o.pair))
            orders.setdefault(o.time,[]).append(replace(o,weight=w))
    if weights:
        raise ValueError("Missing historical orders")
    book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
    ref=replay(book,trend,"stopped",MARKETS[0],left,right)[0]
    with (SHAPE/name/"focus"/"minute.csv").open(encoding="utf-8") as file:
        row=next(r for r in csv.DictReader(file) if r["rule"]=="favor" and
                 r["period"]=="full" and r["market"]=="normal")
        if not math.isclose(float(row["net"]),ref[2],abs_tol=1e-10):
            raise ValueError("Historical baseline mismatch")
    if name=="early":
        data,assets,origin=early.panel(),early.EARLY,early.ORIGIN
    else:
        data=np.load("data/flow_main.npy",mmap_mode="r")[:,:,:365*96]
        assets,origin=ASSETS,rsi_2021.ORIGIN
    yield from verify(name,orders,trend,bars,data,assets,origin,left,right)


def run():
    rows=[]
    for name in ("2021","early"):
        rows.extend(past(name))
    a=panel()
    books={k:v for k,v in inputs().items() if k!="blind"}
    bars=load(books,a,False)
    for name,(orders,trend) in books.items():
        filtered={t:batch for t,batch in orders.items()
                  if not stamp("2024-11-01")<=t<stamp("2024-12-01")}
        rows.extend(verify(name+"_skip_nov24",filtered,trend,bars,a,POOL,ORIGIN,FIRST,LAST))
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"checks.csv","basket rule market "+FIELDS,rows)


if __name__=="__main__":
    run()
