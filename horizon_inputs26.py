"""Causal multi-resolution inputs. Candle aggregation never includes the open bar."""
import argparse
import csv
import json
import os
from pathlib import Path
import numpy as np

from book_models26 import PILOT_PATH,digest
from horizon_books26 import CACHE
from market import utc,stamp
from minute_spot import read,MINUTE,ROOT
from models26 import inputs, lower_priority
from spot_archive import ASSETS,DAY,months,following

BOOKS = ("10s","30s","1m","5m","15m","1h")
CANDLES = {"4h":(1,240),"24h":(5,288),"30d":(60,720),"365d":(1440,365)}
SCALES = BOOKS+tuple(CANDLES)


def combine(data,step):
    """Pool completed second slots. Mask a bin when less than half its slots exist."""
    b = data.reshape(len(data),-1,step,data.shape[-1])
    n = np.isfinite(b[:,:,:,0]).sum(2)
    pooled = np.nansum(b,axis=2)/np.maximum(1,n[:,:,None])
    pooled[2*n<step]=np.nan
    return pooled.astype(np.float32)


def bars(raw,step):
    o,h,l,c,_,vol,trades,taker = raw.T
    def group(x):
        return x.reshape(-1,step)
    amount = group(vol).sum(1)
    ratio = np.divide(group(taker).sum(1),amount,out=np.full_like(amount,.5),where=amount>0)
    return np.column_stack((np.log(c[step-1::step]/o[::step]),
           np.log(group(h).max(1)/group(l).min(1)),np.log1p(amount),
           np.log1p(group(trades).sum(1)),ratio))


def completed(v,stops,step,length):
    # stops are the number of completed minutes since the UTC-aligned source start.
    ends = stops//step
    if ends.min()<length or ends.max()>len(v):
        raise ValueError("Missing calendar history")
    return v[ends[:,None]+np.arange(-length,0)]


def load(asset,dates,excluded,hashes):
    blocks = []
    for month in dates:
        p = ROOT/f"{asset}USDT-1m-{month}.zip"
        hashes[p.name]=digest(p)
        arr = read(asset,month)
        start = stamp(month+"-01")
        for day in excluded:
            i = (day-start)//MINUTE
            if 0<=i<len(arr):
                arr[i:i+1440] = np.nan
        blocks.append(arr)
    return np.vstack(blocks)


def build(path):
    lower_priority()
    ref = path.with_suffix(".horizons.json")
    info = json.loads(ref.read_text(encoding="utf-8"))
    if info["ledger"]!=digest(path) or info["code"]!=digest(Path(__file__).with_name("horizon_books26.py")):
        raise ValueError("Stale book data")
    with path.open(encoding="utf-8") as file:
        keys = [(int(r["signal"]),ASSETS.index(r["asset"])) for r in csv.DictReader(file) if r["quote_ms"]]
    index = {k:i for i,k in enumerate(keys)}
    if not keys or len(index)!=len(keys):
        raise ValueError("Missing or repeated signal")
    values = {}
    seen = set()
    for day,asset,token,checksum in info["files"]:
        file = CACHE/(token+".npz")
        if digest(file)!=checksum:
            raise ValueError("Book cache mismatch")
        with np.load(file,allow_pickle=False) as archive:
            seq = archive["slow"]
            ids = [index[t,ASSETS.index(asset)] for t in archive["signals"]]
            if seen.intersection(ids):
                raise ValueError("Duplicate session")
            seen.update(ids)
            arrays = (archive["fast"],seq[:,-30:],seq[:,-60:],seq[:,-300:],
                      combine(seq[:,-900:],5),combine(seq,15))
            for name,a in zip(BOOKS,arrays,strict=True):
                if name not in values:
                    values[name] = np.empty((len(keys),*a.shape[1:]),dtype=np.float32)
                values[name][ids] = a
    if len(seen)!=len(keys):
        raise ValueError("Missing sessions")
    first = utc(min(keys)[0]-365*DAY)[:7]
    dates = list(months(first,following(utc(max(keys)[0])[:7])))
    start = stamp(first+"-01")
    _,excluded = inputs()
    hashes = {}
    btc = load("BTC",dates,excluded,hashes)
    reference = {name:bars(btc,step)[:,0] for name,(step,_) in CANDLES.items()}
    for asset in sorted({i for _,i in keys}):
        raw = btc if asset==0 else load(ASSETS[asset],dates,excluded,hashes)
        ids = [i for i,k in enumerate(keys) if k[1]==asset]
        stops = np.array([(keys[i][0]-start)//MINUTE for i in ids])
        for name,(step,length) in CANDLES.items():
            v = np.column_stack((bars(raw,step),reference[name]))
            v[~np.isfinite(v).all(axis=1)] = np.nan
            if name not in values:
                values[name] = np.empty((len(keys),length,v.shape[1]),dtype=np.float32)
            values[name][ids] = completed(v,stops,step,length)
        print(ASSETS[asset],len(ids),flush=True)
    output = path.with_suffix(".multi.npz")
    meta = dict(ledger=digest(path),code=digest(Path(__file__)),book_index=digest(ref),
                minute_hashes=hashes,excluded=sorted(excluded))
    with output.with_suffix(".part").open("wb") as file:
        np.savez_compressed(file,keys=keys,meta=json.dumps(meta,sort_keys=True),**values)
    os.replace(output.with_suffix(".part"),output)
    print(output,output.stat().st_size)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--path",type=Path,default=PILOT_PATH)
    build(parser.parse_args().path)
