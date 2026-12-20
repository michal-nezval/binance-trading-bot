"""Spot cross-quote relative price at decision, independent of delayed diagnostics."""
from pathlib import Path
import json
import numpy as np
from walk40 import (ASSETS,CACHE,DAY,END,LAST,PLAN,VERSION,atomic,digest,lower_priority,
                    months,stamp,utc,save_csv,verify,load)
from intraday40 import rates
from winners51 import DATES
from verify40 import check

OUT = Path("reports/relative60")
SPEC = json.loads(Path("plan60.json").read_text())
DELAY,_,BUY,SELL = rates("normal")
COST = float(10000*np.log(BUY/SELL))


def sources():
    return {f:digest(Path(f)) for f in ("relative60.py","plan60.json","walk40.py")}


def discounts(c,t,field=3):
    if c.shape!=t.shape or c.shape[-2:]!=(len(ASSETS),4) or field not in (0,3):
        raise ValueError("Invalid panels")
    active = ((c[...,1]+c[...,2])>0)&((t[...,1]+t[...,2])>0)
    if not (np.isfinite(c).all() and np.isfinite(t).all() and
            (c[...,field]>0).all() and (t[...,field]>0).all()):
        raise ValueError("Invalid quote")
    ratios = np.log(c[...,field]/t[...,field])
    out = np.full(ratios.shape,np.nan)
    for i in range(len(ASSETS)):
        peers = active.copy()
        peers[...,i] = False
        valid = active[...,i]&(peers.sum(-1)>=4)
        if valid.any():
            peer_values = np.where(peers[valid],ratios[valid],np.nan)
            mid = np.nanmedian(peer_values,axis=-1)
            out[...,i][valid] = 10000*(mid-ratios[...,i][valid])
    return out


def decisions(prev,c,t):
    """Only the final minute strictly preceding each decision."""
    data = []
    for prior,panel in zip(prev,(c,t)):
        midnight = np.concatenate((prior[None],panel[:-1,-1]),axis=0)
        data.append(np.concatenate((midnight[:,None],panel[:,14:15*(LAST-1):15]),axis=1))
    return discounts(*data)


def scores(gap):
    return np.where(gap>COST,gap-COST,0.)


def main():
    lower_priority()
    before = sources()
    OUT.mkdir(exist_ok=True,parents=True)
    meta = verify()
    quotes = ("USDC","USDT")
    gaps,later,vol,times = [],[],[],[]
    prev = None
    for m in months("2024-12",END):
        data = []
        for q in quotes:
            with load(meta,q,m) as f:
                data.append(f["day"])
        if prev is not None:
            times.append(stamp(m+"-01")+np.arange(len(data[0]),dtype=np.int64)*DAY)
            gaps.append(decisions(prev,*data))
            delayed = [panel[:,DELAY:15*LAST:15] for panel in data]
            later.append(discounts(*delayed,field=0))
            vol.append(np.stack([v[...,1]>0 for v in delayed],axis=0))
        prev = [v[-1,-1].copy() for v in data]
    np.testing.assert_array_equal(np.concatenate(times),DATES)
    gap = np.concatenate(gaps)
    check(gap.shape==(len(DATES),LAST,len(ASSETS)) and before==sources(),"Shape or source mismatch")
    out = OUT/"scores.npz"
    np.savez_compressed(out,t=DATES,USDC=scores(gap),USDT=scores(-gap))
    path = OUT/"diagnostics.npz"
    np.savez_compressed(path,gap=gap,delayed=np.concatenate(later),buy_available=np.concatenate(vol,axis=1))
    atomic(OUT/"training.json",json.dumps(dict(spec=SPEC,cost=COST,trainer=before,sources=VERSION,
        scores=digest(out),diagnostics=digest(path),manifest=digest(CACHE/"manifest.json")),indent=2))


if __name__=="__main__":
    main()
