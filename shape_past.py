"""Re-check the two-day ranking on earlier market cycles, keeping the weekly eligibility."""
import argparse
from pathlib import Path

import numpy as np

import early
import rsi_2021
from exits import Exit
from flow_screen import load_assets
from market import STEP, stamp, utc
from regime_test import entries, FIRST
from report import save_csv
from rsi_size import groups
from shape_minute import combine, run, FOCUS
from shape_screen import OUT, values_at, make_orders
from spot_archive import DAY, ASSETS
from technical_test import signal
from trend_shape import select

VARIANTS=("weekly","recent","blend","agree")


def past(name,online,variants=VARIANTS):
    if name=="early":
        panel=early.panel()
        assets,origin,periods,opts=early.EARLY,early.ORIGIN,early.PERIODS,{}
    else:
        assets,origin,opts=ASSETS,rsi_2021.ORIGIN,rsi_2021.SOURCE
        path=Path("data/flow_main.npy")
        panel=(np.load(path,mmap_mode="r")[:,:,:365*96] if path.exists()
               else load_assets(assets,"2021-01","2022-01"))
        start,mid=rsi_2021.BEGIN,stamp("2021-07-01")
        periods=(("feb_jun",start,mid),("jul_dec",mid,FIRST),("full",start,FIRST))
    _,left,right=periods[-1]
    _,rev,mom=entries(panel,assets,panel[3,0],origin,left,right)
    alt={}
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    for d,baseline in mom.items():
        k=(d-origin)//STEP
        metrics=values_at(panel,assets,assets,k)
        alt[d]=baseline if metrics is None else make_orders(panel,assets,select(metrics,"recent"),d,k)
    if online:
        early.download([("recent",g) for g in alt.values()],**opts)
    cache={}
    gaps=[]
    trend={d+STEP:Exit("day",hold=1440) for d in mom}

    def build(chosen):
        batches={**rev,**chosen}
        rows=[]
        for d in sorted(batches):
            for o in batches[d]:
                if not np.isfinite(o.open):
                    continue
                if (o.pair,o.time) not in cache:
                    raw=early.archive((o.pair,d,False),**opts)
                    window,missing=early.minutes(o,raw)
                    gaps.extend([o.pair,utc(o.time),utc(ts)] for ts in missing)
                    cache[o.pair,o.time]=window
                rows.append((o,d in mom,signal(panel,o,assets,origin)))
        return dict(groups("guarded",rows,cache))

    ref,new=build(mom),build(alt)
    book={r:[] for r in variants}
    for t in sorted(ref.keys() | new.keys()):
        for r in variants:
            batch=combine(ref.get(t,[]),new.get(t,[]),r) if t in trend else ref[t]
            if batch:
                book[r].append((t,batch))
    save_csv(folder/"missing.csv","pair planned_utc missing_utc",gaps)
    run(name,prebuilt=(book,periods,trend),variants=variants)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    p.add_argument("--focus",action="store_true")
    args=p.parse_args()
    for name in ("2021","early"):
        past(name,args.download,FOCUS if args.focus else VARIANTS)
