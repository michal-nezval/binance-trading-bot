"""Separate L2 replacements for interrupted hours. Original archive and replay stay intact."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv
import gzip
import io
import json
import os
import time

import causal94 as p
import replay32 as b
from availability92 import decode

ROOT=b.BASE/"data/overlay94"
OUT=b.BASE/"reports/overlay94"
CODE=("causal94.py","overlay94.py","availability92.py",*b.SOURCES)


def sources():
    return {f:b.digest(b.BASE/f) for f in CODE}


def init():
    b.init()
    b.local.execute("set memory_limit='850MB'")


def jobs(clean,bad,extra):
    tasks=[]
    for key,sha in sorted(bad.items()):
        day,a,h=key
        earlier={k:clean[k] for k in clean_chain(clean,key)}
        tasks.append((key,sha,earlier))
    for key in sorted(extra):
        day,a,h=key
        if h!=0:
            raise ValueError("Unexpected trade exclusion")
        chain={key:clean[key]}
        for i in range(1,24):
            k=day,a,i
            if k not in clean or clean[k][0] is not None or clean[k][1]!=chain[day,a,i-1][2]+1:
                break
            chain[k]=clean[k]
        tasks.append((key,None,chain))
    return tasks


def clean_chain(clean,key):
    d,a,h=key
    before=clean.get((d,a,h-1))
    return p.history(clean,key,before[2]+1) if before else []


def build(job):
    key,sha,prior=job
    day,asset,h=key
    if sha is not None:
        rows=p.recover(b.local,prior,key,sha)
    else:
        rows=list(p.r.replay(b.local,prior,day,asset,hours=len(prior)))
    stream=io.StringIO(newline="")
    writer=csv.writer(stream)
    writer.writerow(b.HEADER)
    counts=Counter()
    start=p.r.stamp(day)+h*p.r.HOUR
    for j,(cut,source,state,lv,ms,rx) in enumerate(rows,1):
        row=[str(v) if v is not None else "" for v in (cut,source,state,ms,rx,*(lv or (None,)*20))]
        counts[decode(row,start+j*p.r.STEP)]+=1
        writer.writerow(row)
    if len(rows)!=(12 if sha else 12*len(prior)):
        raise ValueError("Incorrect length")
    data=gzip.compress(stream.getvalue().encode("ascii"),compresslevel=3,mtime=0)
    path=ROOT/f"{day}-{asset}-{h:02d}.csv.gz"
    b.write(path,data)
    return [day,asset,h,len(rows),b.digest(path)],counts


def run():
    version=sources()
    clean,bad,extra=p.inventory()
    tasks=jobs(clean,bad,extra)
    records=[]
    counts=Counter()
    status=dict(start=time.time(),pid=os.getpid(),total=len(tasks),completed=0)
    def publish(state):
        status.update(state=state,updated=time.time(),completed=len(records),counts=dict(counts))
        p.r.atomic(OUT/"status.json",json.dumps(status,indent=2))
    publish("running")
    try:
        with ProcessPoolExecutor(max_workers=2,initializer=init) as pool:
            for i in range(0,len(tasks),20):
                if (ROOT/"pause").exists() or b.shutil.disk_usage(ROOT).free<b.FLOOR+1_000_000_000:
                    publish("paused")
                    return
                if sources()!=version:
                    raise ValueError("Changed overlay code")
                pending=[(job[0],pool.submit(build,job)) for job in tasks[i:i+20]]
                for key,task in pending:
                    try:
                        row,parts=task.result()
                    except Exception as exc:
                        raise ValueError(f"{key}: {exc}") from exc
                    records.append(row)
                    counts.update(parts)
                publish("running")
        if sources()!=version or p.inventory()!=(clean,bad,extra):
            raise ValueError("Inputs changed")
        ledger=OUT/"ledger.csv"
        p.r.save_csv(ledger,"day asset hour rows digest",records)
        p.r.atomic(OUT/"manifest.json",json.dumps(dict(sources=version,ledger=b.digest(ledger),
                   interrupted=len(bad),extra=len(extra),counts=counts),indent=2))
        publish("done")
    except Exception as exc:
        status["issue"]=str(exc)[:360]
        publish("failed")
        raise


if __name__=="__main__":
    p.r.lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    with b.single_instance(ROOT/"build.lock") as locked:
        if locked:
            run()
