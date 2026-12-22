"""Extend the audited print simulator to the earlier USDC archive. Local inputs only."""
from concurrent.futures import ProcessPoolExecutor
import json
import os
import shutil
import time

import tape95 as t
from tape95 import m,o


ROOT=m.BASE/"data/tape100"
OUT=m.BASE/"reports/tape100"
EARLY=t.DAYS[:-len(t.TEST)]
CAP=17_000_000_000


def sources():
    return dict(**t.version(),extension=m.digest(m.BASE/"tape100.py"),
                history=m.digest(m.OUT/"verified.json"),recent=m.digest(t.OUT/"manifest.json"))


def path(day,asset):
    m.check(day in EARLY and asset in m.ASSETS,"Bad extension date")
    return ROOT/f"{day}-{asset}.npz"


def build(job):
    day,asset,record,code=job
    raw,reference,n=record
    dst=path(day,asset)
    meta=dst.with_suffix(".json")
    if dst.exists() and meta.exists():
        old=json.loads(meta.read_text())
        if old["code"]==code and old["record"][:3]==list(record) and m.digest(dst)==old["record"][3]:
            return dst.name,old["record"],dst.stat().st_size
    ref,expected=m.candles(day,asset)
    m.check(expected==reference and ref[:,6].sum()==n,"Mismatched candles")
    source=m.target(day,0,asset,"raw",quote="USDC")
    prints=t.tape(dict(path=source,asset=asset,day=day,sha=raw),ref)
    market=t.f.Market(prints,ref[:,3])
    del prints
    t.save(dst,market,raw,reference,day,asset)
    del market
    entry=[*record,m.digest(dst)]
    t.read(dst,day,asset,entry)
    m.atomic(meta,json.dumps(dict(code=code,record=entry)))
    return dst.name,entry,dst.stat().st_size


def run():
    m.check(t.DAYS==EARLY+t.TEST and bool(t.manifest()),"Unexpected test range")
    code=sources()
    inventory=o.inventory()
    jobs=[(d,k,inventory[d,k],code) for d in EARLY for k in m.ASSETS]
    bound=sum(v[2]*24+20000 for _,_,v,_ in jobs)
    m.check(bound<CAP and shutil.disk_usage(ROOT).free>m.FLOOR+bound,"Insufficient storage")
    state=dict(pid=os.getpid(),start=time.time(),total=len(jobs),bound=bound,bytes=0)
    files={}
    def publish(status,issue=""):
        state.update(state=status,completed=len(files),issue=issue,updated=time.time())
        m.atomic(OUT/"status.json",json.dumps(state,indent=2))
    publish("running")
    try:
        with ProcessPoolExecutor(max_workers=4,initializer=m.lower_priority) as pool:
            for start in range(0,len(jobs),32):
                m.check(sources()==code and shutil.disk_usage(ROOT).free>m.FLOOR+500000000,
                        "Changed source or insufficient space")
                if (ROOT/"pause").exists():
                    publish("paused")
                    return
                for name,row,size in pool.map(build,jobs[start:start+32]):
                    files[name]=row
                    state["bytes"]+=size
                publish("running")
        m.check(len(files)==len(jobs) and state["bytes"]<=bound and sources()==code and
                inventory==o.inventory(),"Stale or incomplete extension")
        m.atomic(OUT/"manifest.json",json.dumps(dict(files=files,sources=code)))
        publish("done")
    except Exception as exc:
        publish("failed",str(exc)[:400])
        raise


def manifest():
    m.check(json.loads((OUT/"status.json").read_text())["state"]=="done","Await early prints")
    info=json.loads((OUT/"manifest.json").read_text())
    m.check(info["sources"]==sources() and
            set(info["files"])=={path(d,k).name for d in EARLY for k in m.ASSETS},"Incomplete history")
    both={**info["files"],**t.manifest()}
    m.check(len(both)==len(t.DAYS)*len(m.ASSETS),"Repeated print tape")
    return both


def read(day,asset,records):
    dst=path(day,asset) if day in EARLY else t.path(day,asset)
    return t.read(dst,day,asset,records[dst.name])


if __name__=="__main__":
    m.lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    with m.single_instance(ROOT/"build.lock") as locked:
        if locked:
            run()
