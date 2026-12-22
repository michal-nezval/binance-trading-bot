"""Fixed same-quote training for 1% dips. Scoring never receives later market rows."""
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from zipfile import ZipFile
import numpy as np
import source107 as src
import evaluate106 as e
import audit99
from learn106 import m,o,s,r,a,design,sigmoid,predict,NAMES
from events107 import ROOT

CUT="2025-06-28"


def schedule():
    expected=src.jobs()
    with (ROOT/"events.csv").open(newline="") as stream:
        rows=[row for row in csv.DictReader(stream) if row["level"]=="1"]
    grid={row["day"]:dict(asset=row["asset"],immediate=int(row["minute"]),
                          breadth=int(row["breadth"]),drop=float(row["change"])) for row in rows}
    m.check(len(grid)==len(rows)==559 and [(d,v["asset"]) for d,v in grid.items() if d<CUT]==expected
            and all(20<=v["immediate"]<=1335 and v["immediate"]%5==0 for v in grid.values()),
            "Bad signal clock")
    return grid


def inventory():
    meta=a.ready94.load(ROOT/"source.json")
    file=ROOT/"archives.csv"
    m.check(meta["plan"]==m.digest(m.BASE/"plan107.json") and meta["code"]==m.digest(m.BASE/"source107.py")
            and meta["signals"]==m.digest(ROOT/"inventory.json") and meta["digest"]==m.digest(file),"Stale input")
    with file.open(newline="") as stream:
        rows=list(csv.DictReader(stream))
    m.check([(row["day"],row["asset"]) for row in rows]==src.jobs(),"Missing days")
    return rows


def raw_day(day,asset,digest):
    raw,h=m.candles(day,asset)
    m.check(h==digest,"Unmatched candle hash")
    return raw


def candle_hash(hashes,day,asset):
    key=day+"-"+asset if day[:7]=="2026-12" else s.usdc28.name(asset,day[:7])
    return hashes[key]


# Keep the six features and estimator identical to the frozen 106 implementation.
# Only the drop limit and admissible fit dates change.
def features(prefix,breadth):
    m.check(prefix.ndim==2 and prefix.shape[1]==8 and len(prefix)>=20 and
            np.isfinite(prefix[-20:]).all() and 4<=breadth<=8,"Bad event prefix")
    close=prefix[:,3]
    change=close[-1]/close[-16]-1
    recent=prefix[-5:,5].sum()
    prior=prefix[-15:-5,5].sum()
    low=np.min(prefix[-15:,2])
    m.check(low>0 and recent>0 and prior>=0 and change<=-.01+1e-12,"Not a valid shock")
    buyer=prefix[-5:,7].sum()/recent
    m.check(0<=buyer<=1+1e-12,"Invalid turnover")
    return np.array([change,breadth,close[-1]/close[-6]-1-change/3,
                     close[-1]/low-1,buyer,np.log((1+recent/5)/(1+prior/10))])



def fit(rows):
    days=[row[0] for row in rows]
    m.check(days==sorted(set(days)) and max(days)<CUT and min(days)>="2024-04-01","Date leakage")
    x=np.stack([row[3] for row in rows])
    y=np.array([row[4] for row in rows],dtype=float)
    n,k=x.shape
    won=(y>0).astype(float)
    m.check(np.isfinite(x).all() and np.isfinite(y).all() and 0<won.mean()<1,"Bad labels")
    sd=x.std(0)
    model=dict(first=days[0],last=days[-1],n=n,mean=x.mean(0).tolist(),
               sd=np.where(sd>1e-12,sd,1.).tolist(),base_probability=float(won.mean()),
               base_net=float(y.mean()))
    z=design(x,model)
    penalty=np.diag(np.r_[0.,np.ones(k)*n/8])
    model["money"]=np.linalg.solve(z.T@z+4*penalty,z.T@y).tolist()
    b=np.zeros(k+1)
    for _ in range(50):
        prob=sigmoid(z@b)
        g=z.T@(prob-won)+penalty@b
        if np.max(np.abs(g))<1e-10:
            break
        h=z.T@((prob*(1-prob))[:,None]*z)+penalty
        b-=np.linalg.solve(h,g)
    else:
        raise ValueError("Logistic fit did not converge")
    model["win"]=b.tolist()
    return model



def original(row,signal,raw):
    day,asset=row["day"],row["asset"]
    path=src.path(day,asset)
    m.check(signal["asset"]==asset and m.digest(path)==row["digest"] and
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



def example(entry):
    row,ev,h=entry
    day,asset=row["day"],row["asset"]
    t=ev["immediate"]
    raw=raw_day(day,asset,h)
    x=features(raw[:t],ev["breadth"])
    audit99.match(x[0],ev["drop"])
    book=original(row,ev,raw)
    y=e.l.value(book,t,asset)
    fill=audit99.reprice(book,"normal",t,o.f.TICKET)
    audit99.match(y,fill["net"] if fill else 0.)
    return (day,t,asset,x,y),int(raw[:,6].sum()),bool(fill)


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan107.json","events107.py","source107.py","fit107.py",
            "evaluate107.py","reports/events107/source.json","reports/events107/inventory.json",
            "reports/events107/archives.csv","reports/events107/events.csv",*e.l.version())}


def freeze():
    code=version()
    if (ROOT/"model.json").exists():
        old=a.ready94.load(ROOT/"model.json")
        m.check(old["inputs"]==code and old["train"]==m.digest(ROOT/"train.csv") and
                old["forecasts"]==m.digest(ROOT/"predictions.csv"),"Changed frozen study")
        print("Already frozen",old["training_prints"])
        return
    grid=schedule()
    refs=inventory()
    hashes=a.ready94.load(s.ROOT/"signals.json")["archives"]
    jobs=[(row,grid[row["day"]],candle_hash(hashes,row["day"],row["asset"])) for row in refs]
    train=[]
    count=filled=0
    with ProcessPoolExecutor(max_workers=3,initializer=m.lower_priority) as pool:
        for record,n,hit in pool.map(example,jobs):
            train.append(record)
            count+=n
            filled+=int(hit)
            if len(train)%50==0:
                print("Verified",len(train),count,flush=True)
    model=fit(train)
    test=[]
    # Load by pair and month to avoid repeatedly decompressing the same archive.
    for day,ev in sorted(grid.items(),key=lambda pair:(pair[1]["asset"],pair[0])):
        if day<s.START:
            continue
        t,k=ev["immediate"],ev["asset"]
        raw=raw_day(day,k,candle_hash(hashes,day,k))
        x=features(raw[:t],ev["breadth"])
        audit99.match(x[0],ev["drop"])
        test.append((day,t,k,x,None))
    test.sort(key=lambda row:row[0])
    m.check(len(train)==284 and len(test)==275 and len(s.dates(s.START,s.END))==539,"Unexpected split")
    net,prob=predict(test,model)
    m.check(code==version(),"Changed model inputs")
    m.save_csv(ROOT/"train.csv","day minute asset "+NAMES+" net",
               [(d,t,k,*x,y) for d,t,k,x,y in train])
    m.save_csv(ROOT/"predictions.csv","day minute asset "+NAMES+" expected probability accept",
               [(d,t,k,*x,float(v),float(u),int(v>0)) for (d,t,k,x,_),v,u in zip(test,net,prob,strict=True)])
    doc=dict(inputs=code,model=model,columns=NAMES.split(),train=m.digest(ROOT/"train.csv"),
             forecasts=m.digest(ROOT/"predictions.csv"),training_prints=count,filled=filled)
    m.atomic(ROOT/"model.json",json.dumps(doc,indent=2,allow_nan=False))
    print(len(train),count,filled,len(test),int((net>0).sum()))


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"fit107.lock") as locked:
        if locked:
            freeze()
