"""Rebuild the post-November evaluation period using only existing verified public archives."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile
import json
import numpy as np
from partial26 import DATES as DEC,MONTH,bars,FOLDER
from history24_source import target
from intraday40 import aggregate,features
from flow89 import (ASSETS,DAY,LAST,stamp,digest,circle,tether,trajectory,lower_priority,atomic,check)

OUT = Path("reports/direction91")
CACHE = Path("data/direction91")
SPEC = json.loads(Path("plan91.json").read_text())


def decode(asset,q,d,prev):
    p = target(d,0,asset,"agg",quote=q)
    h,member = p.with_suffix(".zip.CHECKSUM").read_text(encoding="ascii").split()
    check(member.lstrip("*")==p.name and digest(p)==h,"Invalid checksum")
    with ZipFile(p) as arc:
        check(arc.namelist()==[p.stem+".csv"],"Wrong zip member")
        with arc.open(p.stem+".csv") as stream:
            data = np.loadtxt(stream,delimiter=",",usecols=range(7),encoding="bytes",
                              converters={6:{b"True":1,b"False":0}.__getitem__},ndmin=2)
    return bars(data,stamp(d),prev),data[0,0],data[-1,0],h


def rebuild(job):
    lower_priority()
    asset,q = job
    raw = (circle if q=="USDC" else tether)(asset,"2026-11")
    control,_,last,h = decode(asset,q,"2026-11-30",raw[-1441,3])
    np.testing.assert_allclose(control,raw[-1440:],atol=1e-6,rtol=1e-7)
    values,hashes = [raw[-1440:]], [h]
    for d in DEC:
        x,start,next_id,h = decode(asset,q,d,values[-1][-1,3])
        check(start==last+1,"Boundary gap")
        last = next_id
        values.append(x)
        hashes.append(h)
    return np.concatenate(values),hashes


def main():
    lower_priority()
    CACHE.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    check(len(DEC)==19 and DEC[0]=="2026-12-01" and DEC[-1]=="2026-12-19","Changed sample")
    jobs = [(a,q) for q in ("USDC","USDT") for a in ASSETS]
    results = {}
    hashes = {}
    with ProcessPoolExecutor(max_workers=3) as pool:
        for (a,q),(data,h) in zip(jobs,pool.map(rebuild,jobs),strict=True):
            results[a,q] = data
            hashes[a+q] = h
            print(a,q,flush=True)
    c,u = [np.stack([results[a,q] for a in ASSETS]) for q in ("USDC","USDT")]
    with np.load(FOLDER/(MONTH+".npz"),allow_pickle=False) as history:
        np.testing.assert_array_equal(history["values"].reshape(len(ASSETS),-1,8),u[:,1440:])
    times = (np.arange(1,len(DEC)+1)[:,None]*1440+15*np.arange(LAST)).ravel()
    extra = trajectory(c.transpose(1,0,2),u.transpose(1,0,2),times)
    base = features(aggregate(c)[0])
    x = np.concatenate((base,extra.reshape(*base.shape[:-1],-1)),axis=3)
    raw = c[:,1440:]
    px = np.divide(raw[:,:,5],raw[:,:,4],out=raw[:,:,3].copy(),where=raw[:,:,4]>0)
    market = np.stack((px,raw[:,:,7],raw[:,:,5]-raw[:,:,7],raw[:,:,3]),axis=2)
    market = market.transpose(1,0,2).reshape(len(DEC),1440,len(ASSETS),4)
    t = np.array([stamp(d) for d in DEC],np.int64)
    check(np.all(np.diff(t)==DAY),"Day gap")
    path = CACHE/"december.npz"
    np.savez_compressed(path,t=t,x=x,market=market,raw=c[:,1440:])
    files = ("december91.py","partial26.py","flow89.py","plan91.json","intraday40.py")
    atomic(OUT/"december.json",json.dumps(dict(spec=SPEC,archives=hashes,sha=digest(path),
           sources={p:digest(Path(p)) for p in files}),indent=2))


if __name__=="__main__":
    main()
