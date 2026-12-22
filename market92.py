"""Reconcile Binance USDC prints with 1m candles and retain closed trade-flow windows."""
import os
for var in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ.setdefault(var,"1")
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from datetime import date,timedelta
from hashlib import sha256
import json
import shutil
import sqlite3
import time
from zipfile import ZipFile
import numpy as np

from candles92 import ASSETS, ROOT, candles, stamp
from history24_source import BASE, FLOOR, USDC_ROOT, weeks, target
from paper_runner import single_instance
from regime25_archive import lower_priority
from report import atomic,save_csv

OUT=BASE/"reports/market92"
CACHE=ROOT/"minutes"
DAYS=tuple(sorted(d for block in weeks() for d in block))
MINUTE=60_000_000
COLUMNS=("open","high","low","close","base","quote","count","buy_quote",
         "buy_count","buy_base","peak_buy_quote","peak_sell_quote","quote_sq",
         "last30_buy","last30_sell","last5_buy","last5_sell","last_trade_us")
FILES=("market92.py","candles92.py","usdc28.py","minute_spot.py","history24_source.py","market.py")


def check(condition,msg):
    if not condition:
        raise ValueError(msg)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def sources():
    return {f:digest(BASE/f) for f in FILES}


side={b"True":1,b"False":0,b"true":1,b"false":0}.__getitem__


def accumulate(panel,x,start,last):
    ids,price,base,quote,t,sell=x.T
    check(len(x) and np.isfinite(x).all() and (price>0).all() and (base>0).all() and
          (quote>0).all() and np.isin(sell,[0.,1.]).all(),"Invalid trade")
    check((ids>=0).all() and (ids<2**53).all() and ids[0]==int(ids[0]) and
          (np.diff(ids)==1).all() and (last is None or ids[0]==last[0]+1),"Trade ID gap")
    check((t==t.astype(np.int64)).all() and t[0]>=start and t[-1]<start+1440*MINUTE
          and (np.diff(t)>=0).all() and (last is None or t[0]>=last[1]),"Trade timestamp error")
    check(np.allclose(price*base,quote,rtol=1e-10,atol=1.1e-8),"Inconsistent quote amount")
    minute,us=np.divmod(t.astype(np.int64)-start,MINUTE)
    left=np.r_[0,np.flatnonzero(np.diff(minute))+1]
    right=np.r_[left[1:],len(x)]-1
    k=minute[left]
    new=panel[k,6]==0
    panel[k[new],0]=price[left[new]]
    panel[k,1]=np.maximum(panel[k,1],np.maximum.reduceat(price,left))
    low=np.minimum.reduceat(price,left)
    panel[k,2]=np.where(new,low,np.minimum(panel[k,2],low))
    panel[k,3]=price[right]
    panel[k,6]+=right-left+1
    buy=1-sell
    b,s=quote*buy,quote*sell
    for col,values in ((4,base),(5,quote),(7,b),(8,buy),(9,base*buy),(12,quote*quote)):
        panel[k,col]+=np.add.reduceat(values,left)
    for col,values in ((10,b),(11,s)):
        panel[k,col]=np.maximum(panel[k,col],np.maximum.reduceat(values,left))
    for col,seconds in ((13,30),(15,5)):
        mask=us>=MINUTE-seconds*1_000_000
        panel[k,col]+=np.add.reduceat(b*mask,left)
        panel[k,col+1]+=np.add.reduceat(s*mask,left)
    panel[k,17]=t[right]
    return int(ids[-1]),int(t[-1])


def finalize(panel,reference,prior_close):
    check(reference.shape==(1440,8) and np.isfinite(reference).all(),"Invalid candles")
    empty=panel[:,6]==0
    for i in np.flatnonzero(empty):
        panel[i,:4]=panel[i-1,3] if i else prior_close
    check(np.array_equal(panel[:,:4],reference[:,:4]),"Candle price mismatch")
    check(np.array_equal(panel[:,6],reference[:,6]),"Candle trade count mismatch")
    diff=np.abs(panel[:,[4,5,7]]-reference[:,[4,5,7]])
    check((diff<=1e-7+1e-10*reference[:,[4,5,7]]).all(),"Candle flow mismatch")
    check((panel[empty,4:]==0).all(),"Flow invented on empty minute")
    return int(empty.sum()),float(diff.max())


def read_day(day,asset,expected,total):
    path=target(day,0,asset,"raw",quote="USDC")
    h,member=path.with_suffix(".zip.CHECKSUM").read_text(encoding="ascii").split()
    check(member.lstrip("*")==path.name and h==expected==digest(path),"Raw archive changed")
    reference,refsha=candles(day,asset)
    prev=(date.fromisoformat(day)-timedelta(days=1)).isoformat()
    prior=candles(prev,asset)[0][-1,3]
    panel=np.zeros((1440,len(COLUMNS)))
    last=first=None
    start=stamp(day)*1000
    with ZipFile(path) as z:
        check(z.namelist()==[path.stem+".csv"] and z.infolist()[0].file_size<2_500_000_000,"Unexpected raw format")
        with z.open(path.stem+".csv") as stream:
            while True:
                batch=stream.readlines(6_000_000)
                if not batch:
                    break
                x=np.loadtxt(batch,delimiter=",",usecols=range(6),converters={5:side},
                             encoding="bytes",ndmin=2)
                last=accumulate(panel,x,start,last)
                if first is None:
                    first=int(x[0,0])
    check(first is not None and last[0]-first+1==total==panel[:,6].sum(),"Index count mismatch")
    empty,err=finalize(panel,reference,prior)
    return panel,dict(first=first,last=last[0],trades=total,empty=empty,max_error=err,raw=h,candles=refsha)


def inventory():
    with closing(sqlite3.connect((USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        index={(d,a):(sha,json.loads(info)["actual"]) for d,a,sha,info in db.execute("""
            select day,asset,digest,detail from items where kind='raw' and ok=1""")}
    check(len(DAYS)==540 and set(index)=={(d,a) for d in DAYS for a in ASSETS},"Incomplete trade inventory")
    return index


def build(job):
    month,asset,entries,version=job
    path=CACHE/f"{asset}USDC-{month}.npz"
    meta=path.with_suffix(".json")
    key=sha256(json.dumps([entries,version],sort_keys=True).encode()).hexdigest()
    if path.exists() and meta.exists():
        old=json.loads(meta.read_text(encoding="utf-8"))
        if old["key"]==key and old["digest"]==digest(path):
            if all(candles(d,asset)[1]==r["candles"] for d,r in old["days"].items()):
                return old
    arr=[]
    days={}
    for d,sha,total in entries:
        try:
            data,stats=read_day(d,asset,sha,total)
        except Exception as exc:
            raise ValueError(f"{asset} {d}: {exc}") from exc
        days[d]=stats
        arr.append(data)
    tmp=path.with_suffix(".part")
    with tmp.open("wb") as stream:
        np.savez_compressed(stream,values=np.stack(arr),days=list(days),asset=asset,columns=COLUMNS)
    tmp.replace(path)
    result=dict(key=key,digest=digest(path),days=days)
    atomic(meta,json.dumps(result))
    return result


def reconcile(records):
    check(set(records)=={(d,a) for d in DAYS for a in ASSETS},"Wrong asset-day grid")
    for asset in ASSETS:
        for before,after in zip(DAYS,DAYS[1:]):
            check(records[before,asset]["last"]+1==records[after,asset]["first"],
                  f"ID gap across midnight {asset} {after}")
    return dict(trades=sum(r["trades"] for r in records.values()),
                empty_minutes=sum(r["empty"] for r in records.values()),
                minutes=1440*len(records),max_amount_error=max(r["max_error"] for r in records.values()),
                boundaries=(len(DAYS)-1)*len(ASSETS))


def run():
    version=sources()
    index=inventory()
    jobs=[(m,a,[(d,*index[d,a]) for d in DAYS if d[:7]==m],version)
          for m in sorted(set(d[:7] for d in DAYS)) for a in ASSETS]
    status=dict(state="running",start=time.time(),pid=os.getpid(),completed=0,total=len(jobs))
    def publish(state):
        status.update(state=state,updated=time.time())
        atomic(OUT/"status.json",json.dumps(status,indent=2))
    records={}
    files={}
    publish("running")
    try:
        with ProcessPoolExecutor(max_workers=2,initializer=lower_priority) as pool:
            for i in range(0,len(jobs),4):
                check(version==sources(),"Source changed during reconciliation")
                if (ROOT/"pause").exists() or shutil.disk_usage(ROOT).free<FLOOR+2_000_000_000:
                    publish("paused")
                    return
                group=jobs[i:i+4]
                for (m,a,_,_),result in zip(group,pool.map(build,group),strict=True):
                    files[f"{a}USDC-{m}.npz"]=result["digest"]
                    records.update({(d,a):r for d,r in result["days"].items()})
                    status.update(completed=len(files),day_pairs=len(records))
                    publish("running")
        summary=reconcile(records)
        cols="first last trades empty max_error raw candles"
        save_csv(OUT/"minutes.csv","day asset "+cols,[[d,a,*(r[k] for k in cols.split())]
                for (d,a),r in sorted(records.items())])
        atomic(OUT/"verified.json",json.dumps(dict(summary=summary,files=files,sources=version,
               columns=COLUMNS,ledger=digest(OUT/"minutes.csv")),indent=2))
        status["summary"]=summary
        publish("verified")
    except Exception as exc:
        status["issue"]=str(exc)[:240]
        publish("failed")
        raise


if __name__=="__main__":
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    CACHE.mkdir(exist_ok=True,parents=True)
    with single_instance(ROOT/"minutes.lock") as locked:
        if locked:
            run()
