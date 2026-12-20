"""Reallocate part of a paired trend entry without increasing the initial weights."""
import argparse
import csv
import math
from dataclasses import replace

import numpy as np

from exits import MARKETS
from market import STEP, stamp
from report import save_csv
from risk_replay import FIELDS, OUT as PRIOR, replay
from rsi_size import groups
from rsi_split import compare,dataset
from shape_screen import OUT, RULES, values_at
from spot_archive import ASSETS


def shift(batch,values,rule):
    if len(batch)!=2 or not values or rule=="original":
        return batch
    a,b=[values[o.pair[:-4]][rule] for o,_ in batch]
    if math.isclose(a,b,abs_tol=1e-12):
        return batch
    amount=.5*min(o.weight for o,_ in batch)
    if a<b:
        amount=-amount
    return [(replace(o,weight=o.weight+delta),bars) for (o,bars),delta in zip(batch,[amount,-amount])]


def measurements(name,book,trend):
    if name in ("main","top"):
        result={}
        with (OUT/name/"metrics.csv").open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                result.setdefault(stamp(r["day"])+STEP,{})[r["asset"]]={k:float(r[k]) for k in RULES}
        return result
    if name=="early":
        import early
        assets,origin,panel=early.EARLY,early.ORIGIN,early.panel()
    else:
        import rsi_2021
        from flow_screen import load_assets
        from pathlib import Path
        path=Path("data/flow_main.npy")
        assets,origin=ASSETS,rsi_2021.ORIGIN
        panel=np.load(path,mmap_mode="r") if path.exists() else load_assets(assets,"2021-01","2022-01")
    return {t:values_at(panel,assets,assets,(t-STEP-origin)//STEP) for t,_ in book if t in trend}


def run(name):
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    rows,bars,periods,trend=dataset(name)
    book=list(groups("guarded",rows,bars))
    data=measurements(name,book,trend)
    with (PRIOR/name/"summary.csv").open(encoding="utf-8") as file:
        reference={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="stopped"}
    summary,daily=[],{}
    for rule in ("original",*RULES):
        trial=[(t,shift(b,data.get(t),rule) if t in trend else b) for t,b in book]
        for market in MARKETS:
            for period,left,right in periods:
                stats,days,_,_=replay(trial,trend,"stopped",market,left,right)
                ref=reference[period,market.label]
                if rule=="original" and any(not math.isclose(float(ref[k]),v,abs_tol=1e-10)
                                            for k,v in zip(FIELDS.split(),stats)):
                    raise ValueError("Reference portfolio changed")
                summary.append([rule,market.label,period,*stats,stats[3]-float(ref["cagr"])])
                if period=="full":
                    daily["available" if rule=="original" else rule,market.label]=days
                    if market.label=="normal":
                        print(name,rule,*(f"{v:+.2%}" for v in stats[3:6]),flush=True)
        save_csv(folder/"tilt.csv","rule market period "+FIELDS+" added_cagr",summary)
    save_csv(folder/"tilt_paired.csv","rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             compare(periods,daily,RULES))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("names",nargs="+",choices=("main","top","early","2021"))
    for name in parser.parse_args().names:
        run(name)
