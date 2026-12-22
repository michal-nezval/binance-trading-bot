"""Recover exact recorded prices during the two preset one-minute buy windows."""
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from zipfile import ZipFile
import json
import numpy as np
import train95
import scale135 as c
import execution135 as e
from execution135 import MIN,m,a,prior
import archives122 as src

ROOT=m.BASE/"reports/ceiling136"
DELAYS=(1,3)


def version():
    return dict(c.version(),**{k:m.digest(m.BASE/k) for k in ("prices136.py","plan136.json",
         "reports/size135/result.json","reports/size135/audit.json","reports/breadth132/archives.csv")})


def read_day(job,early,files):
    day,t,k=job
    asset=m.ASSETS[k]
    f=prior.r.f
    name=day+"-"+asset+".npz"
    if day in prior.r.ref.b.OLD:
        file=f.path(day,asset)
        record=early[name]
        book=f.tape.read(file,day,asset,record)
        raw=src.path(day,asset)
    else:
        record=files[name]
        book=e.r.tape.read(day,asset,files)
        raw=m.target(day,0,asset,"raw",quote="USDC")
    candles,sha=m.candles(day,asset)
    m.check(m.digest(raw)==record[0] and sha==record[1],"Different prints")
    np.testing.assert_array_equal(candles[:,3],book.close)
    ends=np.cumsum(candles[:,6].astype(np.int64))
    start=m.stamp(day)*1000
    consumed=0
    result=[]
    with ZipFile(raw) as z,z.open(raw.stem+".csv") as stream:
        for delay in DELAYS:
            minute=t+delay
            begin,end=map(int,ends[minute-1:minute+1])
            m.check(consumed<=begin<=end,"Invalid slice")
            chunk=list(islice(stream,begin-consumed,end-consumed))
            consumed=end
            x=np.empty((0,5))
            if chunk:
                x=np.loadtxt(chunk,delimiter=",",usecols=(1,2,3,4,5),converters={5:m.side},encoding="bytes",ndmin=2)
                if day<"2025-01-01":
                    x[:,3]*=1000
                x[:,3]-=start
            m.check(len(x)==end-begin and (x[:,3]//MIN==minute).all(),"Wrong minute")
            for side,mask,cols in ((book.buy,0,(2,1)),(book.sell,1,(1,2))):
                rows=x[x[:,4]==mask]
                lo,hi=side.boundaries[minute:minute+2]
                np.testing.assert_array_equal(rows[:,3],side.times[lo:hi])
                for vals,col in zip((side.amount,side.other),cols,strict=True):
                    np.testing.assert_array_equal(np.rint(rows[:,col]*1e8),np.diff(vals[lo:hi+1]))
            result.append((day,delay,t,asset,book.close[t-1],book.close[minute-1],len(x),x[x[:,4]==0,:4]))
    return result


def run():
    code=version()
    info=a.ready94.load(c.ROOT/"result.json")
    m.check(info["code"]==c.version() and a.ready94.load(c.ROOT/"audit.json")["source"]==m.digest(c.ROOT/"result.json"),
           "Invalid capacity reference")
    jobs=sorted((day,*group["broad3"]) for day,group in prior.r.schedule().items() if "broad3" in group)
    early,files=prior.r.f.manifest(),e.r.tape.manifest()
    ROOT.mkdir(exist_ok=True,parents=True)
    records=[]
    arrays={}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for rows in pool.map(lambda job:read_day(job,early,files),jobs):
            for row in rows:
                arrays[row[0]+"_"+str(row[1])]=row[-1]
                records.append((*row[:-1],len(row[-1])))
    m.check(len(records)==len(arrays)==110 and version()==code,"Incomplete windows")
    sha=train95.save(ROOT/"prints.npz",**arrays)
    path=ROOT/"windows.csv"
    m.save_csv(path,"day delay minute asset limit arrival prints buys",records)
    m.atomic(ROOT/"input.json",json.dumps(dict(code=code,sha=sha,windows=m.digest(path)),indent=2))
    print(len(records),sum(r[-2] for r in records),sum(r[-1] for r in records))


if __name__=="__main__":
    m.lower_priority()
    run()
