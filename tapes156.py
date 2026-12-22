"""Verify complete older spot tapes, retain exact prints that any declared order can reach."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from functools import lru_cache
import json
from zipfile import ZipFile
import numpy as np
import source156 as g
import fills141 as sim
from source156 import m,CACHE,ROOT,LOAD
from fills141 import e

CUT=CACHE/"cuts"
MIN=60_000_000
GAPS={("ETHUSDT","2021-01-11"),("XRPUSDT","2021-04-22"),("DOGEUSDT","2021-04-23")}


def version():
    return dict(g.version(),**{k:m.digest(m.BASE/k) for k in ("tapes156.py","fills93.py","fills141.py",
        "execution135.py","size111.py","reports/early156/signals.json")})


def read():
    info=LOAD(ROOT/"signals.json")
    m.check(g.version()==info["code"],"Changed source")
    return info


@lru_cache(4)
def monthly(symbol,month):
    return g.bars(symbol,month)


def cutoff(raw,t):
    # No later decision than t+60; last permissible sale begins at t+63.
    # After that retain enough actual sales for the largest order at the
    # smallest price observed in either possible entry bar, even at 0.5%.
    low=min(raw[t+1,2],raw[t+3,2])
    volume=raw[t+63:,5]-raw[t+63:,7]
    guaranteed=volume/raw[t+63:,1]
    more=np.searchsorted(np.cumsum(guaranteed),500*1.01/(.005*low))+1
    return min(1440,t+63+int(more))


def build(job):
    quote,day,t,asset,record,minute,code=job
    symbol=asset+quote
    src=CACHE/record["name"]
    dest=CUT/f"{symbol}-{day}.npz"
    meta=dest.with_suffix(".json")
    m.check(src.name==symbol+"-trades-"+day+".zip" and m.digest(src)==record["sha"],"Changed tape")
    ref,month=monthly(symbol,day[:7])
    m.check(ref==minute,"Candle source drift")
    raw=month[int(day[-2:])-1]
    end=cutoff(raw,t)
    key=[record["sha"],minute["sha"],code,t,end]
    if dest.exists() and meta.exists():
        saved=LOAD(meta)
        if saved["key"]==key and m.digest(dest)==saved["sha"]:
            return saved
    start=m.stamp(day)*1000
    grid=np.zeros((1440,len(m.COLUMNS)))
    parts=[]
    last=None
    n=0
    with ZipFile(src) as z,z.open(src.stem+".csv") as stream:
        while True:
            batch=stream.readlines(6000000)
            if not batch:
                break
            x=np.loadtxt(batch,delimiter=",",usecols=range(6),converters={5:m.side},encoding="bytes",ndmin=2)
            x[:,4]*=1000
            last=m.accumulate(grid,x,start,last)
            n+=len(x)
            idx=(x[:,4]-start)//MIN
            keep=((x[:,5]==0)&((idx==t+1)|(idx==t+3)))|((x[:,5]==1)&(idx>=t+2)&(idx<end))
            if keep.any():
                part=x[keep,1:]
                part[:,3]-=start
                parts.append(part)
    try:
        m.finalize(grid,raw,raw[0,3])
    except ValueError as exc:
        bad=np.flatnonzero(grid[:,6]!=raw[:,6])
        if (symbol,day) not in GAPS or str(exc)!="Candle price mismatch" or not len(bad):
            raise
        return dict(key=key,day=day,asset=asset,quote=quote,n=n,kept=0,
                    gap=str(exc),count_mismatch=bad.tolist())
    m.check((symbol,day) not in GAPS,"Refresh quarantine")
    data=np.concatenate(parts) if parts else np.empty((0,5))
    m.check(n==int(raw[:,6].sum()) and n>0,"Wrong count")
    e.o.f.Market(data,raw[:,3])
    tmp=dest.with_suffix(".part")
    with tmp.open("wb") as file:
        np.savez_compressed(file,close=raw[:,3],data=data)
    tmp.replace(dest)
    row=dict(key=key,day=day,asset=asset,quote=quote,name=dest.name,sha=m.digest(dest),n=n,kept=len(data))
    m.atomic(meta,json.dumps(row))
    return row


def run():
    code=version()
    info=read()
    files=LOAD(ROOT/"archives.json")
    m.check(files["source"]==code["reports/early156/signals.json"],"Unverified selection")
    minutes={r["name"]:r for r in info["sources"]}
    CUT.mkdir(exist_ok=True,parents=True)
    jobs=[]
    for event,record in zip(info["events"],files["records"],strict=True):
        quote,day,t,k=event
        jobs.append((*event,record,minutes[k+quote+"-1m-"+day[:7]+".zip"],code))
    # No daily tape can grow in memory with the full-day number of prints.
    used=sum(path.stat().st_size for path in CACHE.iterdir() if path.is_file())
    bound=0
    for quote,day,t,k,*_ in jobs:
        raw=monthly(k+quote,day[:7])[1][int(day[-2:])-1]
        bound+=int(raw[t+1:cutoff(raw,t),6].sum())*41+100000
    m.check(used+bound<g.LIMIT,"Insufficient compact tape budget")
    print("jobs",len(jobs),"raw bytes",used,"bound",bound,flush=True)
    rows=[]
    with ProcessPoolExecutor(4,initializer=m.lower_priority) as pool:
        futures=[pool.submit(build,j) for j in jobs]
        for task in as_completed(futures):
            rows.append(task.result())
            if len(rows)%10==0:
                print(len(rows),sum(r["n"] for r in rows),flush=True)
    rows.sort(key=lambda r:r["day"])
    m.check({(r["asset"]+r["quote"],r["day"]) for r in rows if "gap" in r}==GAPS,"Gap mismatch")
    m.check(version()==code and LOAD(ROOT/"archives.json")==files,"Source drift")
    m.atomic(ROOT/"tapes.json",json.dumps(dict(code=code,manifest=m.digest(ROOT/"archives.json"),rows=rows),indent=2))
    print(len(rows),sum(r["n"] for r in rows),sum(r["kept"] for r in rows))


if __name__=="__main__":
    m.lower_priority()
    run()
