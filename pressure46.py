"""Use delayed public USD-M data only as a covariate for simulated BTC spot trades."""
from pathlib import Path
import json
import numpy as np
from futures46 import MONTHS,ROOT,read,spot
from minute_spot import ROOT as SPOT
from timing45 import (DAY,LEFT,RIGHT,LAST,OUT as BASE,atomic,digest,stamp,train,
                      lower_priority,sources as base_sources)

OUT = Path("reports/pressure46")
RULES = json.loads(Path("plan46.json").read_text())
NAMES = ("basis","change5","change60")+tuple(f"{k}{n}" for n in (5,15,60)
                for k in ("perp_taker","taker_gap","volume_ratio"))


def sources():
    return dict(base_sources(),**{f:digest(Path(f)) for f in ("pressure46.py","plan46.json","futures46.py",
            str(ROOT/"manifest.json"),str(OUT/"external.npz"),str(BASE/"scores.npz"))})


def features(perp,cash,decisions):
    # Each row is [close, quote turnover, aggressive buy turnover]. Row i closes at i+1.
    if (cash.shape!=perp.shape or cash.shape[1]!=3 or not np.isfinite(cash).all()
            or not np.isfinite(perp).all() or np.any(decisions<62) or np.any(decisions>len(cash))):
        raise ValueError("Invalid minute history")
    stop = decisions-1
    available = (perp[:,1]>0)&(cash[:,1]>0)
    prefix = np.r_[0,np.cumsum(~available,dtype=np.int64)]
    valid = prefix[stop]-prefix[stop-61]==0
    basis = 10000*np.log(perp[:,0]/cash[:,0])
    latest = basis[stop-1]
    cols = [latest,latest-basis[stop-6],latest-basis[stop-61]]
    for n in (5,15,60):
        def sums(series):
            windows = np.lib.stride_tricks.sliding_window_view(series[:,1:],n,axis=0)
            return windows[stop-n].sum(axis=-1)
        p,s = sums(perp),sums(cash)
        pv,sv = np.where(valid,p[...,0],1.),np.where(valid,s[...,0],1.)
        pf,sf = p[...,1]/pv,s[...,1]/sv
        cols.extend((pf,pf-sf,np.log(pv/sv)))
    x = np.stack(cols,axis=-1).astype(np.float32)
    x[~valid] = 0.
    if not np.isfinite(x).all():
        raise ValueError("Invalid pressure")
    return x,valid


def prepare():
    if digest(BASE/"scores.npz")!=RULES["control"]:
        raise ValueError("Changed baseline")
    manifest = json.loads((ROOT/"manifest.json").read_text())["files"]
    if [m["month"] for m in manifest]!=list(MONTHS):
        raise ValueError("Incomplete manifest")
    OUT.mkdir(exist_ok=True,parents=True)
    perp,cash,sha = [],[],{}
    for record in manifest:
        month = record["month"]
        bars,observed = read(month)
        if observed!=record:
            raise ValueError("Changed external data")
        perp.append(bars[:,[3,5,7]])
        cash.append(spot("BTC",month)[:,[3,5,7]])
        sha[month] = digest(SPOT/f"BTCUSDT-1m-{month}.zip")
    start = stamp(MONTHS[0]+"-01")
    days = np.arange(start+DAY,RIGHT,DAY,dtype=np.int64)
    minutes = (days[:,None]-start)//60000+np.arange(LAST,dtype=np.int64)*15
    values,valid = features(np.concatenate(perp),np.concatenate(cash),minutes)
    np.savez_compressed(OUT/"external.npz",t=days,x=values,valid=valid)
    atomic(OUT/"coverage.json",json.dumps(dict(spot=sha,quarters=int(valid.size),
           skipped=int((~valid).sum()),test_skipped=int((~valid[days>=LEFT]).sum())),indent=2))


def extra(t):
    with np.load(OUT/"external.npz",allow_pickle=False) as data:
        clock = data["t"]
        indices = np.searchsorted(clock,t)
        np.testing.assert_array_equal(clock[indices],t)
        return NAMES,data["x"][indices],data["valid"][indices]


if __name__=="__main__":
    lower_priority()
    prepare()
    train(OUT,sources,RULES,extra)
