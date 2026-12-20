"""Causal multi-window book features for the timestamped example archive."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from pathlib import Path
from hashlib import sha256
import json
import sqlite3
import math
import numpy as np
from panel43 import (ASSETS,DAY,STEP,HOUR,USDC_ROOT,connection,lower_priority,segments,
                     target,snapshot,sample,stamp,digest,atomic,save_csv)
from history24 import tasks
from intraday40 import LAST,utc

OUT = Path("reports/depth54")
CACHE = Path("data/depth54")
RULES = json.loads(Path("plan54.json").read_text())
OFFSETS = (-300000,-30000,-1)
NAMES = ("spread","log_depth","imbalance")+tuple(
    f"{key}_{seconds}s" for seconds in (30,300) for key in ("spread_change","log_depth_change","imbalance_change","mid_return"))
START,END = "2026-11-01","2026-12-01"


def sources():
    return {f:digest(Path(f)) for f in ("plan54.json","depth54.py","history24.py","paired36.py","panel43.py","liquidity.py")}


def inventory():
    with closing(sqlite3.connect((USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("begin")
        known = {(d,h,a,k):sha for d,h,a,k,sha in db.execute(
            "select day,h,asset,kind,digest from items where day>=? and day<?",(START,END))}
        failed = {r[0] for r in db.execute("select distinct day from failures")}
        days = [d for d in sorted({k[0] for k in known}) if d not in failed and all(k in known for k in tasks([d]))]
        if not days:
            raise ValueError("No complete USDC days")
        jobs = {(d,a):[] for d in days for a in ASSETS}
        for s in segments(db,days,require_raw=True):
            for start in range(s.start,s.stop,HOUR):
                h = (start-stamp(s.day))//HOUR
                jobs[s.day,s.asset].append((h,known[s.day,h,s.asset,"orderbook"],s.start,s.stop))
    return days,jobs


def compress(book):
    if book["state"]!="ok":
        return book["state"],None
    if book["receipt_age"]<0:
        raise ValueError("Future quote")
    values = sample(book)
    if values["state"]!="ok":
        return values["state"],None
    if values["imbalance"] is None:
        return "unbounded",None
    return "ok",np.array([values["spread"],math.log1p(values["bid10"]+values["ask10"]),
                          values["imbalance"],values["mid"]])


def at(books,t):
    parts = []
    for delta in OFFSETS:
        record = books.get(t+delta)
        if record is None:
            return "gap",None
        start,stop,status,values = record
        if start>t+OFFSETS[0] or stop<t:
            return "gap",None
        if status!="ok":
            return status,None
        parts.append(values)
    old,recent,now = parts
    result = list(now[:3])
    for prev in (recent,old):
        result.extend(now[:3]-prev[:3])
        result.append(10000*(now[3]/prev[3]-1))
    return "ok",result


def build(job):
    d,a,items,signature = job
    dest = CACHE/(d+"-"+a+".npz")
    key = sha256(json.dumps([signature,d,a,items],sort_keys=True).encode()).hexdigest()
    if dest.exists():
        with np.load(dest,allow_pickle=False) as data:
            if data["key"].item()==key:
                return d,a,digest(dest)
    midnight = stamp(d)
    books = {}
    with connection() as c:
        c.execute("set threads=1")
        for hour,expected,start,stop in items:
            path = target(d,hour,a,"orderbook",quote="USDC")
            if digest(path)!=expected:
                raise ValueError("Changed file "+str(path))
            first = midnight+hour*HOUR
            cutoffs = [first+i*STEP+delta for i in range(1,5) for delta in OFFSETS]
            for time,book in snapshot(c,path,cutoffs).items():
                books[time] = (start,stop,*compress(book))
    x = np.full((LAST,len(NAMES)),np.nan)
    states = []
    for i in range(LAST):
        state,values = at(books,midnight+i*STEP)
        states.append(state)
        if state=="ok":
            x[i]=values
    temp = dest.with_suffix(".part")
    with temp.open("wb") as f:
        np.savez_compressed(f,x=x,states=states,key=key)
    temp.replace(dest)
    return d,a,digest(dest)


def read():
    meta = json.loads((CACHE/"manifest.json").read_text())
    if meta["sources"]!=sources():
        raise ValueError("Stale features")
    days = meta["days"]
    x = np.empty((len(days),LAST,len(ASSETS),len(NAMES)))
    status = np.empty(x.shape[:-1],dtype="U24")
    for j,d in enumerate(days):
        for i,a in enumerate(ASSETS):
            path = CACHE/(d+"-"+a+".npz")
            if digest(path)!=meta["files"][path.name]:
                raise ValueError("Damaged cache")
            with np.load(path,allow_pickle=False) as data:
                x[j,:,i] = data["x"]
                status[j,:,i] = data["states"]
    ok = status=="ok"
    np.testing.assert_array_equal(ok,np.isfinite(x).all(axis=-1))
    return np.array([stamp(d) for d in days],dtype=np.int64),x,status


def main():
    lower_priority()
    days,jobs = inventory()
    signature = sources()
    CACHE.mkdir(parents=True,exist_ok=True)
    OUT.mkdir(parents=True,exist_ok=True)
    files = {}
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        for d,a,sha in pool.map(build,[(d,a,items,signature) for (d,a),items in jobs.items()]):
            files[d+"-"+a+".npz"]=sha
            if len(files)%len(ASSETS)==0:
                print(d,len(files),flush=True)
    if sources()!=signature:
        raise ValueError("Sources changed during build")
    atomic(CACHE/"manifest.json",json.dumps(dict(days=days,fields=NAMES,sources=signature,files=files),indent=2))
    t,x,status = read()
    save_csv(OUT/"inputs.csv","decision asset state "+" ".join(NAMES),
             ([utc(int(t[d])+i*STEP),ASSETS[a],status[d,i,a],*x[d,i,a]]
              for d,i,a in np.ndindex(status.shape)))
    print(np.unique(status,return_counts=True))


if __name__=="__main__":
    main()
