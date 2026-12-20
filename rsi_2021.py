"""Replay February to December 2021, with January restricted to warmup."""
import argparse
from pathlib import Path

import numpy as np

from early import archive, download, minutes
from flow_screen import load_assets
from market import stamp, utc
from regime_test import entries, replay, FIRST
from report import save_csv
from spot_archive import ASSETS, DAY
from technical_test import signal

ORIGIN=stamp("2021-01-01")
BEGIN=stamp("2021-02-01")
OUT=Path("reports/rsi/2021")
SOURCE=dict(assets=ASSETS,start=BEGIN,end=FIRST,root=Path("data/minutes_2021"))


def plan():
    path=Path("data/flow_main.npy")
    a=(np.load(path,allow_pickle=False)[:,:,:365*96] if path.exists()
       else load_assets(ASSETS,"2021-01","2022-01"))
    _,rev,mom=entries(a,ASSETS,a[3,0],ORIGIN,BEGIN,FIRST)
    stats,_,_=replay(a,ASSETS,rev,mom,BEGIN,FIRST,origin=ORIGIN)
    if stats[0]!=190 or abs(stats[2]-.40458221403628447)>1e-8:
        raise ValueError("Quarter-hour control changed")
    groups={**rev,**mom}
    rows=[(o,d in mom,signal(a,o,ASSETS,ORIGIN)) for d in sorted(groups) for o in groups[d]]
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"orders.csv","pair planned_utc trend open capacity weight rsi14",
             ([o.pair,utc(o.time),int(t),o.open,o.capacity,o.weight,ind.rsi14 if ind else ""]
              for o,t,ind in rows))
    return rows


def prepare():
    rows=plan()
    bars={}
    gaps=[]
    for o,t,ev in rows:
        raw=archive((o.pair,o.time//DAY*DAY,False),**SOURCE)
        bars[o.pair,o.time],missing=minutes(o,raw)
        gaps.extend([o.pair,utc(o.time),utc(ts)] for ts in missing)
    save_csv(OUT/"missing.csv","pair entry_utc missing_utc",gaps)
    mid=stamp("2021-07-01")
    return rows,bars,(("feb_jun",BEGIN,mid),("jul_dec",mid,FIRST),("full",BEGIN,FIRST))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    if parser.parse_args().download:
        SOURCE["root"].mkdir(exist_ok=True,parents=True)
        download([("2021",[o]) for o,_,_ in plan()],**SOURCE)
    from rsi_split import run
    run("2021")
