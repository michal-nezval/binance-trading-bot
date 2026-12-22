"""Reconcile the 540-day Spot USDC archive at five-minute cutoffs, without training."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import time

from anchor32_fetch import FIELDS
from history24_source import BASE, ASSETS, FLOOR, weeks, write
from paper_runner import single_instance
from recovery32 import OUT, inventory, connection, replay, lower_priority, atomic, save_csv

ROOT=BASE/"data/recovery32"
STATUS=OUT/"status.json"
SOURCES=("anchor32.py","recovery32.py","replay32.py","history24_source.py","market.py")
HEADER=["cutoff_ms","source","state","event_ms","receipt_ns",*FIELDS[4:]]
WORKERS=4


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def init():
    global local
    lower_priority()
    local=connection()
    local.execute("set threads=1")
    local.execute("set memory_limit='600MB'")


def encode(rows):
    buf=io.StringIO(newline="")
    writer=csv.writer(buf)
    writer.writerow(HEADER)
    counts=Counter()
    for cut,source,state,lv,ms,rx in rows:
        if (state=="ok")!=(lv is not None) or (lv and len(lv)!=20):
            raise ValueError("Invalid book output")
        counts[source if lv else state]+=1
        writer.writerow((cut,source,state,ms,rx,*(lv or (None,)*20)))
    if sum(counts.values())!=288:
        raise ValueError("Incomplete day")
    return gzip.compress(buf.getvalue().encode("ascii"),compresslevel=3,mtime=0),dict(counts)


def build(job):
    day,asset,hours,version=job
    path=ROOT/f"{day}-{asset}USDC.csv.gz"
    meta=path.with_suffix(".json")
    key=hashlib.sha256(json.dumps([day,asset,hours,version],sort_keys=True).encode()).hexdigest()
    if path.exists() and meta.exists():
        old=json.loads(meta.read_text(encoding="utf-8"))
        if old.get("key")==key and old["digest"]==digest(path):
            return day,asset,old
    idx={(day,asset,h):row for h,row in enumerate(hours) if row is not None}
    payload,counts=encode(replay(local,idx,day,asset))
    result=dict(key=key,digest=hashlib.sha256(payload).hexdigest(),counts=counts)
    write(path,payload)
    atomic(meta,json.dumps(result))
    return day,asset,result


def publish(state,started,completed,total,counts,errors):
    data=dict(state=state,pid=os.getpid(),start=started,updated=time.time(),
              completed=completed,total=total,counts=dict(counts),errors=errors)
    atomic(STATUS,json.dumps(data,indent=2))


def run():
    started=time.time()
    counts=Counter()
    errors=[]
    done=[]
    days=sorted(d for block in weeks() for d in block)
    total=len(days)*len(ASSETS)
    publish("indexing",started,0,total,counts,errors)
    try:
        index=inventory()
        version={name:digest(BASE/name) for name in SOURCES}
        # Cover the full date range early, with fixed order independent of prices.
        order=[d for offset in range(7) for d in days[offset::7]]
        jobs=[(d,a,[index.get((d,a,h)) for h in range(24)],version) for d in order for a in ASSETS]
        with ProcessPoolExecutor(max_workers=WORKERS,initializer=init) as pool:
            for start in range(0,total,16):
                if (ROOT/"pause").exists() or shutil.disk_usage(ROOT).free<FLOOR+2_000_000_000:
                    publish("paused",started,len(done),total,counts,errors)
                    return
                if any(digest(BASE/name)!=sha for name,sha in version.items()):
                    raise ValueError("Source changed during replay")
                pending=[(job,pool.submit(build,job)) for job in jobs[start:start+16]]
                for job,future in pending:
                    try:
                        day,a,meta=future.result()
                    except Exception as exc:
                        errors.append([job[0],job[1],type(exc).__name__,str(exc)[:180]])
                        if len(errors)>=5:
                            raise
                        continue
                    counts.update(meta["counts"])
                    done.append([day,a,meta["digest"],meta["key"]])
                publish("running",started,len(done),total,counts,errors)
        save_csv(OUT/"days.csv","day asset digest key",sorted(done))
        atomic(OUT/"sources.json",json.dumps(version,indent=2))
        if len(done)+len(errors)!=total or sum(counts.values())!=288*len(done):
            raise ValueError("Unreconciled results")
        publish("errors" if errors else "done",started,len(done),total,counts,errors)
    except Exception as exc:
        errors.append(["","",type(exc).__name__,str(exc)[:180]])
        publish("failed",started,len(done),total,counts,errors)
        raise


if __name__=="__main__":
    lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    with single_instance(ROOT/"replay.lock") as acquired:
        if acquired:
            run()
