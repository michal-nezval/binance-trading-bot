"""One timestamp per shock. Bind the decision panel to verified prints for all assets."""
from concurrent.futures import ProcessPoolExecutor
from types import SimpleNamespace
import csv
import json
from zipfile import ZipFile
from pathlib import Path
import shutil
import numpy as np
import source110 as src
import fit107 as f
from execution108 import m,r,s,a,o
from source110 import OUT

ROOT=src.ROOT/"windows"
BUDGET=3_000_000_000


def cohort(prefix):
    m.check(prefix.shape==(20,8,8) and np.isfinite(prefix).all(),"Expected twenty closed minutes")
    start=prefix[4,:,3]
    end=prefix[19,:,3]
    active=(prefix[:5,:,5].sum(0)>0)&(prefix[-5:,:,5].sum(0)>0)
    drops=end/start-1
    mask=(end<=start*.97)&active
    ranked=np.argsort(np.where(mask,drops,np.inf),kind="stable")[:int(mask.sum())]
    m.check(len(ranked)>=4 and (start>0).all() and (end>0).all(),"Not a shock")
    return [m.ASSETS[i] for i in ranked],drops.tolist()


def schedule():
    raw=s.load()
    prior={**raw["old_usdc"],**raw["prints"]}
    m.check(tuple(prior)==s.dates("2024-04-01",s.END),"Bad calendar")
    events={d:row["signal"] for d,row in prior.items() if row["signal"]}
    hashes=a.ready94.load(s.ROOT/"signals.json")["archives"]
    slices={day:[] for day in events}
    for asset in m.ASSETS:
        for day,ev in events.items():
            t=ev["immediate"]
            panel=f.raw_day(day,asset,f.candle_hash(hashes,day,asset))
            slices[day].append(panel[t-20:t])
    rows={}
    for day,parts in slices.items():
        rank,returns=cohort(np.stack(parts,axis=1))
        ev=events[day]
        m.check(rank[0]==ev["asset"] and len(rank)==ev["breadth"] and
                returns[m.ASSETS.index(rank[0])]==ev["drop"],"Selection differs from 104")
        rows[day]=dict(minute=ev["immediate"],rank=rank,returns=returns)
    m.check(len(rows)==55,"Missing decision date")
    return rows,hashes


def inventory():
    info=a.ready94.load(OUT/"source.json")
    path=OUT/"archives.csv"
    m.check(info["plan"]==m.digest(m.BASE/"plan110.json") and info["code"]==m.digest(m.BASE/"source110.py")
            and info["signals"]==m.digest(s.ROOT/"signals.json") and info["digest"]==m.digest(path),
            "Unverified print panel")
    with path.open(newline="") as stream:
        rows=list(csv.DictReader(stream))
    m.check([(row["day"],row["asset"]) for row in rows]==src.jobs(),"Wrong trade archives")
    return {(row["day"],row["asset"]):row for row in rows}


def original(row,raw):
    day,asset=row["day"],row["asset"]
    path=src.path(day,asset)
    m.check(m.digest(path)==row["digest"] and
            str(path.relative_to(m.BASE))==row["path"],"Changed source")
    n=int(raw[:,6].sum())
    grid=np.zeros((1440,len(m.COLUMNS)))
    start=m.stamp(day)*1000
    data=np.empty((n,5))
    pos=0
    last=None
    with ZipFile(path) as z,z.open(path.stem+".csv") as stream:
        while True:
            batch=stream.readlines(6_000_000)
            if not batch:
                break
            x=np.loadtxt(batch,delimiter=",",usecols=range(6),converters={5:m.side},encoding="bytes",ndmin=2)
            if day<"2025-01-01":
                x[:,4]*=1000
            last=m.accumulate(grid,x,start,last)
            data[pos:pos+len(x)]=x[:,1:]
            pos+=len(x)
    m.check(n==pos and n>0,"Trade count mismatch")
    m.finalize(grid,raw,raw[0,3])
    data[:,3]-=start
    return o.f.Market(data,raw[:,3])




def trimmed(side,lo,hi):
    return SimpleNamespace(times=side.times[lo:hi],amount=side.amount[lo:hi+1]-side.amount[lo],
                           other=side.other[lo:hi+1]-side.other[lo])


def window(book,t):
    # Every possible entry is in [t+1,t+4). Last possible sale starts at t+63.
    # Retain enough subsequent sell prints to liquidate the largest allowed position.
    buys=book.buy
    sells=book.sell
    ceiling=max(float(buys.take(t+delay,t+delay+1,o.f.TICKET,share).got)
                for delay,share,_ in o.f.PLAN["scenarios"].values())
    share=min(v[1] for v in o.f.PLAN["scenarios"].values())
    target=int(sells.amount[sells.boundaries[t+63]])+int(np.ceil(ceiling*1.01*o.f.UNITS/share))+1
    hi=min(len(sells.times),int(np.searchsorted(sells.amount,target)))
    return SimpleNamespace(close=book.close,buy=trimmed(buys,buys.boundaries[t+1],buys.boundaries[t+4]),
                           sell=trimmed(sells,sells.boundaries[t+3],hi))


def path(day,k):
    return ROOT/(day+"-"+k+".npz")


def prepare(job):
    day,k,t,h,old,record,code=job
    dst=path(day,k)
    meta=dst.with_suffix(".json")
    rawkey=old["digest"] if old else record[0]
    tag=[day,k,t,rawkey,h,code]
    if dst.exists() and meta.exists():
        info=a.ready94.load(meta)
        if info["tag"]==tag and info["record"][3]==m.digest(dst):
            return dst.name,info
    raw=f.raw_day(day,k,h)
    if old:
        book=original(old,raw)
    else:
        m.check(record[1]==h,"Changed tape reference")
        book=r.tape.t.read(r.tape.path(day,k) if day in r.tape.EARLY else r.tape.t.path(day,k),day,k,record)
    np.testing.assert_array_equal(raw[:,3],book.close)
    n=len(book.buy.times)+len(book.sell.times)
    m.check(n==int(raw[:,6].sum()),"Wrong total trades")
    cut=window(book,t)
    length=len(cut.buy.times)+len(cut.sell.times)
    m.check(shutil.disk_usage(ROOT).free>src.FLOOR+length*24+100000,"Free space limit")
    r.tape.t.save(dst,cut,rawkey,h,day,k)
    saved=[rawkey,h,length,m.digest(dst)]
    compressed=r.tape.t.read(dst,day,k,saved)
    for sc in o.SCENARIOS:
        delay,share,buy,_=o.f.rates(sc)
        for budget in (o.f.TICKET,o.f.TICKET/8):
            full=book.buy.take(t+delay,t+delay+1,budget/buy,share)
            small=compressed.buy.take(t+delay,t+delay+1,budget/buy,share)
            m.check(full==small,"Changed entry")
            if full.got:
                for sale in (t+2*delay+1,t+60+delay):
                    m.check(book.sell.take(sale,1440,full.got,share)==
                            compressed.sell.take(sale,1440,full.got,share),"Changed sale")
    info=dict(tag=tag,record=saved,prints=n,size=dst.stat().st_size)
    m.atomic(meta,json.dumps(info))
    return dst.name,info


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan110.json","source110.py","panel110.py",
            "fit107.py","reports/selection110/source.json","reports/selection110/archives.csv",
            "reports/shocks104/result.json","reports/shocks104/audit.json",*r.version(),*s.version())}


def run():
    code=version()
    rows,hashes=schedule()
    files=r.tape.manifest()
    older=inventory()
    ROOT.mkdir(exist_ok=True,parents=True)
    jobs=[]
    for d,ev in rows.items():
        for k in m.ASSETS:
            rec=None if d<s.START else files[path(d,k).name]
            jobs.append((d,k,ev["minute"],f.candle_hash(hashes,d,k),older.get((d,k)),rec,code["panel110.py"]))
    m.atomic(OUT/"selection.json",json.dumps(rows,indent=2))
    parts={}
    total=0
    with ProcessPoolExecutor(max_workers=3,initializer=m.lower_priority) as pool:
        for name,info in pool.map(prepare,jobs):
            parts[name]=info
            total+=info["size"]
            m.check(total<=BUDGET,"Disk budget exceeded")
            if len(parts)%40==0:
                print(len(parts),total,flush=True)
    m.check(len(parts)==440 and version()==code and files==r.tape.manifest(),"Incomplete selection panel")
    manifest=dict(inputs=code,files=parts,size=total,prints=sum(q["prints"] for q in parts.values()),
                  selection=m.digest(OUT/"selection.json"))
    m.atomic(OUT/"panel.json",json.dumps(manifest,indent=2))
    print("trades",manifest["prints"])


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"panel110.lock") as locked:
        if locked:
            run()
