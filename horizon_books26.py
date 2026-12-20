"""Reconstruct 100 ms and one-second samples ending at the original entry decision."""
import argparse
from collections import defaultdict,deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import csv
from hashlib import sha256
from itertools import groupby
import json
import math
import os
from pathlib import Path

import numpy as np

from book26 import (ASSETS,HOUR,connection,fingerprint,jobs,lower_priority,sources,stamp,
                    target,verified)
from book_models26 import PILOT_PATH,digest
from sequence26 import CHANNELS
from ws_replay import Side

CACHE = Path("data/horizon26")


def frame(bid,ask):
    p,q = -bid.keys[0],ask.keys[0]
    if p>=q:
        raise ValueError("Crossed quotes")
    mid = (p+q)/2
    bids,buy = bid.levels(mid)
    asks,sell = ask.levels(mid)
    if not buy+sell:
        return None
    sizes = [(math.fsum(px*s for px,s in bids[:n]),math.fsum(px*s for px,s in asks[:n]))
             for n in (1,5)]
    return (mid,10000*(q-p)/mid,buy/(buy+sell),math.log1p(buy+sell),
            *((b-a)/(b+a) for b,a in sizes),*(math.log1p(b+a) for b,a in sizes))


def events(c,path,fast):
    """Same first usable update per second as ws_replay, plus denser observations near entry."""
    data = c.execute("""select event_time,received_time//1000000,received_time,event_type='snapshot',
                      side='bid',price::double,quantity::double
                      from read_parquet(?,file_row_number=true) order by file_row_number""",[str(path)])
    def rows():
        while chunk:=data.fetchmany(8192):
            yield from chunk
    bid,ask = Side(-1),Side(1)
    last = -1
    for (t,rx,_,base),updates in groupby(rows(),key=lambda r:r[:4]):
        for r in updates:
            (bid if r[4] else ask).change(r[5],r[6],base)
        if base or not -1000<=rx-t<=3000 or t//100<=last//100:
            continue
        if t//1000==last//1000 and t//1000 not in fast:
            continue
        if not bid.covered() or not ask.covered():
            yield t,rx,None
            continue
        last = t
        yield t,rx,frame(bid,ask)


def encode(history,step,length):
    t,_,last = history[-1]
    out = np.full((length,len(CHANNELS)),np.nan)
    seq = list(history)
    indices = np.array([s//step for s,_,_ in seq])-t//step+length-1
    first = np.searchsorted(indices,0)
    out[indices[first:]] = [f for _,_,f in seq[first:]]
    out[:,0] = 10000*(out[:,0]/last[0]-1)
    return out.astype(np.float32)


def capture(stream,wanted):
    slow,fast = deque(maxlen=3600),deque(maxlen=100)
    pending = dict(wanted)
    result = {}
    for t,rx,f in stream:
        if f is None or (slow and (t-slow[-1][0]>5000 or rx-slow[-1][1]>5000
                                   or rx<slow[-1][1])):
            slow.clear()
            fast.clear()
            if f is None:
                continue
        if fast and t//100<=fast[-1][0]//100:
            continue
        fast.append((t,rx,f))
        if slow and t//1000<=slow[-1][0]//1000:
            continue
        slow.append((t,rx,f))
        if t in pending:
            signal,receipt = pending.pop(t)
            if receipt!=rx or min(t,rx)<signal:
                raise ValueError("Different entry clock")
            result[signal] = (encode(fast,100,100),encode(slow,1000,3600))
            if not pending:
                break
    if pending:
        raise ValueError(f"Unmatched decisions: {list(pending)[:3]}")
    return result


def worker(task):
    job,wanted,token = task
    day,asset,_,windows,hashes = job
    path = CACHE/(token+".npz")
    if not path.exists():
        start = stamp(day)
        frames = {}
        with closing(connection()) as c:
            c.execute("set threads=1")
            for w in windows:
                decisions = {t:v for t,v in wanted.items() if w.earliest<=v[0]<w.cutoff}
                if not decisions:
                    continue
                ranges = {s for t in decisions for s in range(t//1000-10,t//1000+1)}
                hours = sorted({(max(w.start,t-d)-start)//HOUR for t in decisions for d in (0,HOUR)})
                def stream():
                    for h in hours:
                        p = verified(target(day,h,asset,"orderbook"),hashes["orderbook",h])
                        yield from events(c,p,ranges)
                frames.update(capture(stream(),decisions))
        if len(frames)!=len(wanted):
            raise ValueError("Decision outside approved segments")
        temp = path.with_suffix(".part")
        with temp.open("wb") as file:
            np.savez_compressed(file,signals=list(frames),fast=[a for a,b in frames.values()],
                                slow=[b for a,b in frames.values()])
        os.replace(temp,path)
    return day,asset,token


def build(path,workers):
    manifest = json.loads(path.with_suffix(".inputs.json").read_text(encoding="utf-8"))
    if digest(path)!=manifest["data_sha256"] or sources()!=manifest["sources"]:
        raise ValueError("Refresh book26.py ledger")
    wanted = defaultdict(dict)
    with path.open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["quote_ms"]:
                wanted[r["day"],r["asset"]][int(r["quote_ms"])] = (int(r["signal"]),int(r["received_ms"]))
    code = digest(Path(__file__))
    tasks = []
    for job in jobs(manifest["start"],manifest["end_exclusive"],manifest["assets"]):
        day,asset = job[:2]
        req = wanted[day,asset]
        if not req:
            continue
        sig = fingerprint(job,manifest["sources"])
        if sig!=manifest["sessions"][day+"-"+asset]:
            raise ValueError("Changed source session")
        token = sha256(repr((code,sig,req)).encode()).hexdigest()
        tasks.append((job,req,token))
    CACHE.mkdir(parents=True,exist_ok=True)
    with np.load(path.with_suffix(".sequences.npz"),allow_pickle=False) as data:
        if data["ledger"].item()!=digest(path):
            raise ValueError("Refresh sequence26.py")
        refs = {tuple(k):v for k,v in zip(data["keys"],data["values"])}
    outputs = []
    with ProcessPoolExecutor(workers,initializer=lower_priority) as pool:
        for day,asset,token in pool.map(worker,tasks):
            file = CACHE/(token+".npz")
            with np.load(file,allow_pickle=False) as data:
                for signal,seq in zip(data["signals"],data["slow"],strict=True):
                    ref = refs.pop((signal,ASSETS.index(asset)))
                    np.testing.assert_allclose(seq[-30:],ref,atol=1e-5,rtol=1e-6,equal_nan=True)
            outputs.append([day,asset,token,digest(file)])
            if len(outputs)%5==0:
                print(len(outputs),len(tasks),len(refs),flush=True)
    if refs or code!=digest(Path(__file__)):
        raise ValueError("Incomplete rebuild")
    from report import atomic
    atomic(path.with_suffix(".horizons.json"),json.dumps(dict(ledger=digest(path),code=code,
           files=outputs),indent=2))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--path",type=Path,default=PILOT_PATH)
    parser.add_argument("--workers",type=int,choices=(1,2,3),default=3)
    args = parser.parse_args()
    build(args.path,args.workers)
