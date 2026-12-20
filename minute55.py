"""Causal one-minute and five-minute trade context on the full matched archive."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import numpy as np
from contrast52 import (ASSETS,BASE,DAY,LEFT,DATES,CONTROL,check,train,verify,digest,atomic,lower_priority,
                        sources as base_sources)
from ungroup53 import OUT as PREVIOUS,pairs
from examples51 import (CACHE as CORPUS,MONTHS,SWITCH,LAST,raw_month,permitted,stamp,following,digest_raw)
from walk40 import load

OUT = Path("reports/minute55")
CACHE = Path("data/minute55")
RULES = json.loads(Path("plan55.json").read_text())
NAMES = tuple(f"{k}_{n}m" for n in (1,5) for k in
              ("move","turnover","aggressor","share15","vs_vwap","empty"))


def sources():
    return {**base_sources(),**{p:digest(Path(p)) for p in ("minute55.py","plan55.json","ungroup53.py",
            "bias52.py",str(CACHE/"features.npz"),str(PREVIOUS/"scores.npz"),str(CORPUS/"manifest.json"))}}


def ratio(a,b):
    return np.divide(a,b,out=np.zeros_like(a,dtype=float),where=b>0)


def inputs(window):
    # [day, decision, minute, asset, channel], ending at decision - 1 minute.
    if window.shape[2:]!=(15,len(ASSETS),4) or not np.isfinite(window).all():
        raise ValueError("Invalid minute context")
    px,buy,sell,close = np.moveaxis(window,-1,0)
    if np.any((px<=0)|(close<=0)|(buy<0)|(sell<0)):
        raise ValueError("Invalid price or flow")
    total = buy+sell
    amount = total.sum(2)
    end = close[:,:,-1]
    cols = []
    for n in (1,5):
        vol = total[:,:,-n:]
        value = vol.sum(2)
        active = buy[:,:,-n:].sum(2)
        qty = (vol/px[:,:,-n:]).sum(2)
        cols.extend((np.log(end/close[:,:,-n-1]),np.log1p(value),
                     ratio(2*active-value,value),ratio(value,amount),
                     ratio(end*qty-value,value),(vol==0).mean(2)))
    return np.stack(cols,axis=-1).astype(np.float32)


def window_inputs(panel,indices):
    bars = panel.reshape(len(panel),96,15,len(ASSETS),4)
    result = np.full((len(indices),LAST,len(ASSETS),len(NAMES)),np.nan,dtype=np.float32)
    result[:,1:] = inputs(bars[indices,:LAST-1])
    prior = indices>0
    result[prior,0] = inputs(bars[indices[prior]-1,95:96])[:,0]
    return result


def prepare(job):
    month,transfer,expected = job
    if transfer:
        with load(verify(),"USDT",month) as f:
            panel = f["day"]
    else:
        panel = raw_month(month)[0]
        check(digest_raw(panel)==expected,"Original minute inputs changed")
    dates = np.arange(stamp(month+"-01"),stamp(following(month)+"-01"),DAY,dtype=np.int64)
    ids = np.flatnonzero(dates>=LEFT if transfer else permitted(dates))
    if month==SWITCH and not transfer:
        check(0 not in ids,"Cross-quote history")
    # Leave the first instant empty until the preceding month's verified data is available.
    result = window_inputs(panel,ids)
    return dates[ids],result,panel[-1,-15:],0 in ids


def series(pool,transfer):
    files = json.loads((CORPUS/"manifest.json").read_text())["files"]
    months = [m for m in MONTHS if not transfer or m>="2024-12"]
    chunks,t,prev = [],[],None
    for dates,x,last,needs_previous in pool.map(prepare,[(m,transfer,files[m]["source"]) for m in months]):
        if needs_previous:
            if prev is None:
                raise ValueError("Missing prior day")
            x[0,0] = inputs(prev[None,None])[0,0]
        t.append(dates)
        chunks.append(x)
        prev = last
    return np.concatenate(t),np.concatenate(chunks)


def build():
    CACHE.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        t,x = series(pool,False)
        u,z = series(pool,True)
    np.testing.assert_array_equal(u,DATES)
    check(np.isfinite(x).all() and np.isfinite(z).all(),"Missing fine-grained data")
    np.savez(CACHE/"features.npz",t=t,x=x,u=u,z=z)
    print("Feature panels",x.shape,z.shape,flush=True)


def extra(t,dates):
    with np.load(CACHE/"features.npz",allow_pickle=False) as data:
        np.testing.assert_array_equal(data["t"],t)
        np.testing.assert_array_equal(data["u"],dates)
        return NAMES,data["x"],data["z"]


if __name__=="__main__":
    lower_priority()
    check(digest(PREVIOUS/"scores.npz")==RULES["reference"],"Changed model 53")
    build()
    train(OUT,sources,RULES,pairs,augment=extra)
