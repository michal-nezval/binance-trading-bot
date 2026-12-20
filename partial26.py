"""Rebuild interim December minutes from local Binance aggregate trades, no downloads."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import os
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from history24_source import target
from market import stamp
from mass24_minutes import CACHE, COLUMNS, examples, lower_priority
from minute_spot import read, MINUTE
from ws_minutes import ASSETS, DAY, N, signals

MONTH = "2026-12"
DATES = tuple(f"{MONTH}-{d:02d}" for d in range(1,20))
FOLDER = Path("data/mass24/partial")


def bars(rows,midnight,previous):
    ids,price,qty,first,last,ts,sell = rows.T
    if (not np.isfinite(rows).all() or np.any(price<=0) or np.any(qty<=0)
            or np.any(np.diff(ids)!=1) or np.any(np.diff(ts)<0) or np.any(first>last)
            or np.any(first[1:]!=last[:-1]+1) or not np.isin(sell,[0.,1.]).all()):
        raise ValueError("Invalid or missing aggregate prints")
    minute = (ts.astype(np.int64)//1000-midnight)//MINUTE
    if minute[0]<0 or minute[-1]>=N:
        raise ValueError("Wrong trade timestamp")
    left = np.r_[0,np.flatnonzero(np.diff(minute))+1]
    right = np.r_[left[1:],len(rows)]-1
    slots = minute[left]
    result = np.zeros((N,8))
    result[slots,0] = price[left]
    result[slots,1] = np.maximum.reduceat(price,left)
    result[slots,2] = np.minimum.reduceat(price,left)
    result[slots,3] = price[right]
    for k,data in enumerate((qty,price*qty,last-first+1,price*qty*(1-sell)),4):
        result[slots,k] = np.add.reduceat(data,left)
    for i in np.flatnonzero(result[:,6]==0):
        result[i,:4] = result[i-1,3] if i else previous
    return result


def prints(asset,date,previous):
    path = target(date,0,asset,"agg")
    checksum = path.with_suffix(".zip.CHECKSUM").read_text(encoding="ascii").split()[0]
    if sha256(path.read_bytes()).hexdigest()!=checksum:
        raise ValueError("Archive changed: "+str(path))
    with ZipFile(path) as archive, archive.open(path.stem+".csv") as stream:
        rows = np.loadtxt(stream,delimiter=",",usecols=range(7),encoding="bytes",
                          converters={6:{b"True":1,b"False":0}.__getitem__},ndmin=2)
    return bars(rows,stamp(date),previous),rows[0,0],rows[-1,0],checksum


def asset_panel(asset):
    november = read(asset,"2026-11")
    test,_,last,checksum = prints(asset,"2026-11-30",november[-N-1,3])
    np.testing.assert_allclose(test,november[-N:],rtol=1e-7,atol=1e-6)
    panel,hashes = [],[checksum]
    close = test[-1,3]
    for date in DATES:
        block,first,end,checksum = prints(asset,date,close)
        if first!=last+1:
            raise ValueError(f"Unverified boundary: {asset} {date}")
        last,close = end,block[-1,3]
        panel.append(block)
        hashes.append(checksum)
    return np.stack(panel),hashes


def build():
    lower_priority()
    FOLDER.mkdir(parents=True,exist_ok=True)
    path = CACHE/(MONTH+".npz")
    if path.exists():
        with np.load(path,allow_pickle=False) as old:
            if "end_exclusive" not in old.files:
                raise ValueError("Do not overwrite a monthly archive")
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        panels,checks = [],[]
        for asset,(panel,hashes) in zip(ASSETS,pool.map(asset_panel,ASSETS)):
            print(asset,"checked",len(panel),flush=True)
            panels.append(panel)
            checks.append(hashes)
    a = np.stack(panels)
    flags = [signals(x)[0] for x in a]
    rows = []
    for i,day in enumerate(DATES):
        events = sorted((int(t),j) for j,mask in enumerate(flags) for t in np.flatnonzero(mask[i]))
        rows.extend(examples(stamp(day),a[:,i],events))
    print(len(rows),"setups",flush=True)
    for dest,data in ((FOLDER/(MONTH+".npz"),dict(values=a,hashes=checks,assets=ASSETS,dates=DATES)),
                      (path,dict(rows=np.array(rows),columns=COLUMNS,bars=len(DATES)*N*len(ASSETS),
                                 digest=sha256(repr(checks).encode()).hexdigest(),
                                 end_exclusive=stamp(DATES[-1])+DAY))):
        tmp = dest.with_suffix(".part")
        with tmp.open("wb") as file:
            np.savez_compressed(file,**data)
        os.replace(tmp,dest)


if __name__=="__main__":
    build()
