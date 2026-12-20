"""Causal intraday labels and execution on validated Binance spot minute panels."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import math
import os
import numpy as np

from periodic27_data import (ASSETS, NAMES, LOOKBACK, STEP, aggregate, digest, stamp, utc,
                             indicators, lower_priority)
from spot_archive import DAY, months, following
from report import atomic
from minute_spot import read as tether
from usdc28 import read as circle

PLAN = json.loads(Path("plan40.json").read_text())
OUT = Path("reports/intraday40")
CACHE = Path("data/intraday40")
LAST = PLAN["last_sell_decision"]
TICKET = PLAN["max_ticket"]
N = 1440
FIELDS = NAMES+("remaining_day",)
END = PLAN["end_exclusive"][:7]
VERSION = {s:digest(Path(s)) for s in ("intraday40.py","plan40.json","periodic27_data.py",
                                        "usdc28.py","minute_spot.py")}


def rates(name):
    delay,share,slip = PLAN["scenarios"][name]
    return delay,share,(1+PLAN["fee"])*(1+slip),(1-PLAN["fee"])*(1-slip)


def execute(day,asset,i,budget,scenario="normal",mark=False):
    """Indices are UTC minutes within a single day. Future outcomes stay out of features."""
    if not (0<=i<LAST and 0<=asset<len(ASSETS) and 0<budget<=TICKET and len(day)==N):
        raise ValueError("Invalid intraday order")
    delay,share,buy,sell = rates(scenario)
    first = i*15+delay
    px,volume,_,_ = day[first,asset]
    paid = min(budget,volume*share*buy)
    if budget<PLAN["minimum_submitted"] or paid<=0:
        return None
    qty = paid/(px*buy)
    if not (0<qty<math.inf):
        raise ValueError("Invalid quantity")
    for k in range(i+1,LAST+1):
        end = k*15-1
        if day[end,asset,3]<=px*(1-PLAN["stop"]):
            reason = "risk"
            break
        if k>=i+3 and day[end,asset,3]<day[end-15,asset,3]<day[end-30,asset,3]:
            reason = "decline"
            break
        if k==LAST:
            reason = "close"
            break
    sale = k*15+delay
    left = qty
    value = 0.
    path = None
    if mark:
        path = list(qty*day[first:sale,asset,3]*sell-paid)
    for j in range(sale,N):
        vwap,_,turnover,close = day[j,asset]
        take = min(left,share*turnover/vwap)
        value += take*vwap
        left -= take
        if mark:
            path.append((value+left*close)*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    net = value*sell-paid
    if mark:
        path[-1] = net
    return first,j,reason,paid,qty,left,value,net,path


def label(panel):
    y = np.zeros((len(panel),LAST,len(ASSETS)),dtype=np.float64)
    count = [0,0]
    for d,day in enumerate(panel):
        for i in range(LAST):
            for a in range(len(ASSETS)):
                trade = execute(day,a,i,TICKET)
                if trade is not None:
                    y[d,i,a] = 10000*trade[7]/TICKET
                    count[0] += 1
                    count[1] += int(trade[5]>0)
    return y,count


def read_month(job):
    q,month = job
    if q not in ("USDC","USDT"):
        raise ValueError("Unknown panel")
    read = circle if q=="USDC" else tether
    raw = np.stack([read(a,month) for a in ASSETS])
    if not np.isfinite(raw).all():
        raise ValueError("Missing minutes")
    bars,_ = aggregate(raw)
    px = np.divide(raw[:,:,5],raw[:,:,4],out=raw[:,:,0].copy(),where=raw[:,:,4]>0)
    data = np.stack((px,raw[:,:,7],raw[:,:,5]-raw[:,:,7],raw[:,:,3]),axis=2)
    panel = data.transpose(1,0,2).reshape(-1,N,len(ASSETS),4)
    if len(panel)*DAY!=stamp(following(month)+"-01")-stamp(month+"-01"):
        raise ValueError("Incomplete month")
    return panel,bars,digest_raw(raw)


def digest_raw(raw):
    import hashlib
    return hashlib.sha256(np.ascontiguousarray(raw)).hexdigest()


def features(bars):
    # One day of warm-up followed by complete UTC days. At decision t use through t-1.
    if len(bars)%96 or len(bars)<192:
        raise ValueError("Incomplete feature window")
    x = indicators(bars[:-1]).reshape(-1,96,len(ASSETS),len(NAMES))[:,:LAST]
    remaining = np.broadcast_to((1-np.arange(LAST)/96)[None,:,None,None],x.shape[:-1]+(1,))
    return np.concatenate([x,remaining.astype(np.float32)],axis=-1)


def prepare(job):
    q,month = job
    panel,bars,sha = read_month(job)
    if q=="USDC":
        y,count = label(panel)
    else:
        y,count = np.empty(0),None
    path = CACHE/f"{q}-{month}.npz"
    with path.with_suffix(".part").open("wb") as file:
        np.savez(file,day=panel,bars=bars,y=y)
    os.replace(path.with_suffix(".part"),path)
    return path.name,dict(source=sha,sha=digest(path),labels=count)


def main():
    lower_priority()
    CACHE.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    jobs = [(q,m) for q,first in (("USDC",PLAN["history"][:7]),("USDT","2024-12"))
            for m in months(first,END)]
    files = {}
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        for name,meta in pool.map(prepare,jobs):
            files[name]=meta
            print(len(files),name,meta["labels"],flush=True)
    if any(digest(Path(p))!=h for p,h in VERSION.items()):
        raise ValueError("Source changed during build")
    atomic(CACHE/"manifest.json",json.dumps(dict(files=files,version=VERSION,assets=ASSETS),indent=2))


if __name__=="__main__":
    main()
