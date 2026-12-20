"""Verify day tapes and retain all prints required by the frozen order rules."""
from pathlib import Path
from zipfile import ZipFile
from functools import lru_cache
import json
import numpy as np
from source71 import OUT,SPEC,ASSETS,LAST,DATES,days,original,utc,digest,check
from intraday40 import PLAN,TICKET,DAY,stamp,circle
from prints65 import side_value
from sequence67 import MIN
from verify40 import read


@lru_cache(maxsize=3)
def candles(asset,month):
    return circle(asset,month)


def bars(asset,day):
    start = (int(day[8:])-1)*1440
    raw = candles(asset,day[:7])
    prior = raw[start-1,3] if start else candles(asset,utc(stamp(day)-DAY)[:7])[-1,3]
    return prior,raw[start:start+1440]


def tape(r,raw):
    path = Path(r["path"])
    check(digest(path)==r["sha"] and path.name==f'{r["asset"]}USDC-trades-{r["day"]}.zip',"Wrong source")
    start = stamp(r["day"])*1000
    total = int(raw[:,6].sum())
    data = np.empty((total,5),dtype=np.float64)
    n = 0
    last = None
    with ZipFile(path) as z,z.open(path.stem+".csv") as stream:
        while True:
            batch = stream.readlines(12_000_000)
            if not batch:
                break
            x = np.loadtxt(batch,delimiter=",",usecols=(0,1,2,3,4,5),converters={5:side_value},ndmin=2)
            ids,px,qty,value,ts,sell = x.T
            check(np.isfinite(x).all() and (px>0).all() and (qty>0).all() and (value>0).all(),"Bad print")
            check((np.diff(ids)==1).all() and (last is None or ids[0]==last+1),"Trade ID gap")
            np.testing.assert_allclose(px*qty,value,rtol=1e-10,atol=1.1e-8)
            data[n:n+len(x)] = x[:,1:]
            last,n = ids[-1],n+len(x)
    check(0<n==total,"Wrong print count")
    px,qty,value,t,sell = data.T
    t -= start
    check(t[0]>=0 and t[-1]<1440*MIN and (np.diff(t)>=0).all(),"Trades outside UTC day")
    idx = t.astype(np.int64)//MIN
    for k,w in [(4,qty),(5,value),(6,None),(7,value*(1-sell))]:
        np.testing.assert_allclose(np.bincount(idx,weights=w,minlength=1440),raw[:,k],rtol=1e-10,atol=1e-7)
    active,first,count = np.unique(idx,return_index=True,return_counts=True)
    actual = np.column_stack((px[first],np.maximum.reduceat(px,first),np.minimum.reduceat(px,first),px[first+count-1]))
    np.testing.assert_array_equal(raw[active,:4],actual)
    return data


def compact(x,slots,prior,raw):
    # Preserve all possible entries. For exits, the account cannot own more
    # than a full ticket divided by the lowest possible buy price.
    px,qty,value,t,sell = x.T
    keep = np.isin(t.astype(np.int64)//(15*MIN),slots)
    is_sell = sell==1
    cap = TICKET/(min(prior,raw[:,2].min())*(1-SPEC["discount"]))
    sold = np.cumsum(qty*sell)
    for delay,share,_ in PLAN["scenarios"].values():
        for i in range(min(slots)+1,LAST+1):
            lo = int(np.searchsorted(t,(15*i+delay)*MIN))
            before = sold[lo-1] if lo else 0
            hi = int(np.searchsorted(sold,before+cap*1.01/share))+1
            keep[lo:hi] |= is_sell[lo:hi]
    return tuple(tuple(col[mask] for col in (t,qty,value,px)) for mask in (keep&~is_sell,keep&is_sell))


def inventory(p):
    info = json.loads((OUT/"sources.json").read_text())
    check(info["spec"]==SPEC and info["archives"]==digest(OUT/"archives.csv"),"Stale files")
    rows = read("archives.csv",OUT)
    check([(r["day"],r["asset"]) for r in rows]==days(p),"Wrong pair days")
    return rows


def prepare(p):
    slots = {}
    for d,i in np.argwhere(p.max(2)>0):
        pair = utc(int(DATES[d]))[:10],ASSETS[p[d,i].argmax()]
        slots.setdefault(pair,[]).append(int(i))
    cache,facts = {},[]
    for n,r in enumerate(inventory(p),1):
        day,a = pair = r["day"],r["asset"]
        prior,raw = bars(a,day)
        x = tape(r,raw)
        streams = compact(x,slots[pair],prior,raw)
        cache[stamp(day),ASSETS.index(a)] = (prior,raw.copy(),streams)
        facts.append([day,a,len(slots[pair]),len(x),sum(len(s[0]) for s in streams)])
        del x
        if n%20==0:
            print("Checked",n,sum(row[3] for row in facts),flush=True)
    return cache,facts
