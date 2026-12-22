"""Read exact trade-throughs only in minutes that can reach a predetermined resting bid."""
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from zipfile import ZipFile
import json
import numpy as np
import tape100 as tape
from model95 import m,o,DAYS,ready94

ROOT=m.BASE/"reports/through126"
STEP=5
GRID=np.arange(5,22*60+16,STEP)
UNIT=o.f.MINUTE
SPEC=json.loads((m.BASE/"plan126.json").read_text())


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan126.json","through126.py","tape100.py","tape95.py",
        "reports/tape100/manifest.json","reports/tape95/manifest.json","reports/entry125/audit.json",
        "fills93.py","intraday40.py","plan40.json","market92.py")}


def bid(px):
    # Synthetic price grid. Whole ticks on a coarse decimal ladder, no finer than 4 significant digits.
    price=np.asarray(px,dtype=float)*.97
    scale=10.**(3.-np.floor(np.log10(price)))
    return np.floor(price*scale)/scale


def schedule(raw):
    close=raw[:,3]
    limit=bid(close[GRID-1])
    live=raw[:,6].reshape(-1,STEP).sum(1)[GRID//STEP-1]>0
    minutes=GRID[:,None]+np.arange(1,STEP)
    possible=live[:,None]&(raw[minutes,6]>0)&(raw[minutes,2]<limit[:,None])
    i,j=np.nonzero(possible)
    return int(live.sum()),[(int(GRID[n]),int(minutes[n,t]),float(limit[n])) for n,t in zip(i,j,strict=True)]


def inventory():
    info=ready94.load(m.OUT/"verified.json")
    m.check(info["sources"]==m.sources(),"Wrong inputs")
    count=0
    requests={}
    for month in sorted({day[:7] for day in DAYS}):
        days=[day for day in m.DAYS if day[:7]==month]
        for asset in m.ASSETS:
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==info["files"][path.name],"Bad source hash")
            with np.load(path,allow_pickle=False) as src:
                m.check(src["days"].tolist()==days and tuple(src["columns"])==m.COLUMNS,"Wrong panel")
                panel=src["values"]
            for di,day in enumerate(days):
                if day==m.DAYS[0]:
                    continue
                raw=panel[di]
                n,jobs=schedule(raw)
                count+=n
                if jobs:
                    ends=np.cumsum(raw[:,6].astype(np.int64))
                    requests[day,asset]=[(t,i,p,int(ends[i-1]),int(ends[i])) for t,i,p in jobs]
    return count,requests


def extract(key,jobs,files):
    day,asset=key
    raw=m.target(day,0,asset,"raw",quote="USDC")
    book=tape.read(day,asset,files)
    m.check(m.digest(raw)==files[f"{day}-{asset}.npz"][0],"Changed raw tape")
    start=m.stamp(day)*1000
    consumed=0
    found=[]
    with ZipFile(raw) as z,z.open(raw.stem+".csv") as stream:
        for t,i,p,begin,end in jobs:
            m.check(consumed<=begin<end and p==bid(book.close[t-1]),"Bad candidate")
            chunk=list(islice(stream,begin-consumed,end-consumed))
            consumed=end
            x=np.loadtxt(chunk,delimiter=",",usecols=(1,2,3,4,5),converters={5:m.side},encoding="bytes",ndmin=2)
            x[:,3]-=start
            m.check(len(x)==end-begin and (x[:,3]//UNIT==i).all(),"Minute not aligned")
            sell=x[x[:,4]==1]
            side=book.sell
            lo,hi=side.boundaries[i:i+2]
            np.testing.assert_array_equal(sell[:,3],side.times[lo:hi])
            np.testing.assert_array_equal(np.rint(sell[:,1]*1e8),np.diff(side.amount[lo:hi+1]))
            np.testing.assert_array_equal(np.rint(sell[:,2]*1e8),np.diff(side.other[lo:hi+1]))
            chosen=sell[sell[:,0]<p]
            if len(chosen):
                found.append([t,i,p,len(chosen),int(chosen[0,3]),int(chosen[-1,3]),
                              int(np.rint(chosen[:,1]*1e8).astype(np.int64).sum())])
    return dict(day=day,asset=asset,events=found)


def run():
    code=version()
    files=tape.manifest()
    count,requests=inventory()
    keys=sorted(requests)
    print(count,len(keys),sum(map(len,requests.values())),flush=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(lambda key:extract(key,requests[key],files),keys))
    m.check(code==version(),"Changed evidence")
    info=dict(code=code,attempts=count,pairs=len(keys),minutes=sum(map(len,requests.values())),results=results)
    m.atomic(ROOT/"events.json",json.dumps(info,indent=2,allow_nan=False))
    print(sum(len(item["events"]) for item in results),flush=True)


if __name__=="__main__":
    m.lower_priority()
    run()
