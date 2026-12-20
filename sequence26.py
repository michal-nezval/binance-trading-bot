"""Rebuild just the last 30 book seconds available at each recorded decision."""
import argparse
from collections import defaultdict,deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import csv
from hashlib import sha256
import json
import math
import os
from pathlib import Path

import numpy as np

from book26 import (ASSETS, HOUR, OUT, books, connection, fingerprint, jobs, lower_priority,
                    sources, stamp)
from book_models26 import PILOT_PATH, digest

STEPS = 30
CHANNELS = ("relative_mid_bps","spread_bps","pressure","log_depth",
            "imbalance1","imbalance5","log_depth1","log_depth5")
CACHE = Path("data/sequence26")


def encode(history):
    """Bucket by UTC second. A gap is masked, never filled from a later quote."""
    data = np.full((STEPS,len(CHANNELS)),np.nan)
    last = history[-1]
    reference = last["bid"]+last["ask"]
    for r in history:
        j = STEPS-1 + r["t"]//1000-last["t"]//1000
        if j<0:
            continue
        if (j>=STEPS or r["received"]>last["received"] or r["t"]>last["t"]
                or np.isfinite(data[j,0])):
            raise ValueError("Noncausal or duplicate snapshot")
        both = r["ask"]+r["bid"]
        volume = r["buyers"]+r["sellers"]
        if volume<=0:
            continue
        def depth(side,n):
            return math.fsum(p*q for p,q in r[side][:n])
        values = [(depth("bids",n),depth("asks",n)) for n in (1,5)]
        data[j] = [10000*(both/reference-1),20000*(r["ask"]-r["bid"])/both,
                   r["buyers"]/volume,math.log1p(volume),
                   *((b-a)/(b+a) for b,a in values),*(math.log1p(b+a) for b,a in values)]
    return data


def capture(events, wanted):
    """Stop as soon as the last requested decision is reached."""
    recent = deque(maxlen=STEPS)
    pending = dict(wanted)
    frames = {}
    for r in events:
        if r["type"]!="book":
            recent.clear()
            continue
        if recent:
            prev = recent[-1]
            if (r["t"]-prev["t"]>5000 or r["received"]-prev["received"]>5000
                    or r["received"]<prev["received"]):
                recent.clear()
            elif r["t"]//1000<=prev["t"]//1000:
                continue
        recent.append(r)
        if r["t"] in pending:
            signal,receipt = pending.pop(r["t"])
            if r["received"]!=receipt or min(r["t"],receipt)<signal:
                raise ValueError("Decision clock mismatch")
            frames[signal] = encode(recent)
            if not pending:
                break
    if pending:
        raise ValueError("Missing signal snapshots")
    return frames


def worker(task):
    job, wanted, token = task
    day,asset,_,_,hashes = job
    path = CACHE/f"{token}.npz"
    if path.exists():
        with np.load(path,allow_pickle=False) as archive:
            return asset,dict(zip(archive["signals"],archive["frames"],strict=True))
    start = stamp(day)
    hours = sorted({(t-start-d)//HOUR for t in wanted for d in (0,STEPS*1000)})
    with closing(connection()) as c:
        c.execute("set threads=1")
        events = (r for h in hours for r in books(c,day,asset,h,hashes["orderbook",h]))
        frames = capture(events,wanted)
    tmp = path.with_suffix(".part")
    with tmp.open("wb") as file:
        np.savez_compressed(file,signals=list(frames),frames=list(frames.values()))
    os.replace(tmp,path)
    return asset,frames


def build(path, workers):
    manifest = json.loads(path.with_suffix(".inputs.json").read_text(encoding="utf-8"))
    if digest(path)!=manifest["data_sha256"] or sources()!=manifest["sources"]:
        raise ValueError("Recreate the ledger with book26.py")
    wanted = defaultdict(dict)
    with path.open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["quote_ms"]]
    for r in rows:
        wanted[r["day"],r["asset"]][int(r["quote_ms"])]=(int(r["signal"]),int(r["received_ms"]))
    code = digest(Path(__file__))
    tasks = []
    for job in jobs(manifest["start"],manifest["end_exclusive"],manifest["assets"]):
        day,asset = job[:2]
        req = wanted[day,asset]
        if not req:
            continue
        sig = fingerprint(job,manifest["sources"])
        if sig!=manifest["sessions"][day+"-"+asset]:
            raise ValueError("Session changed, rerun book26.py")
        tasks.append((job,req,sha256(repr((code,sig,req)).encode()).hexdigest()))
    CACHE.mkdir(parents=True,exist_ok=True)
    lookup = {}
    with ProcessPoolExecutor(workers,initializer=lower_priority) as pool:
        for i,(asset,frames) in enumerate(pool.map(worker,tasks),1):
            lookup.update({(int(t),asset):v for t,v in frames.items()})
            if i%10==0:
                print(i,len(tasks),len(lookup),flush=True)
    keys, values = [],[]
    for r in rows:
        k = int(r["signal"]),r["asset"]
        frame = lookup[k]
        for field in ("pressure","spread_bps","log_depth"):
            if r[field] and not math.isclose(frame[-1,CHANNELS.index(field)],float(r[field]),abs_tol=1e-8):
                raise ValueError("Snapshot differs from original decision")
        keys.append([k[0],ASSETS.index(k[1])])
        values.append(frame)
    if len(lookup)!=len(keys) or code!=digest(Path(__file__)):
        raise ValueError("Unmatched data or source changed")
    output = path.with_suffix(".sequences.npz")
    with output.with_suffix(".part").open("wb") as f:
        np.savez_compressed(f,keys=keys,values=values,channels=CHANNELS,source=code,ledger=digest(path))
    os.replace(output.with_suffix(".part"),output)
    print(output,len(values),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--path",type=Path,default=PILOT_PATH)
    parser.add_argument("--workers",type=int,choices=(1,2,3),default=3)
    args = parser.parse_args()
    build(args.path,args.workers)
