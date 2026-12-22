"""Directional one-second spot discount feasibility on the joint raw archive."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from io import BytesIO
from zipfile import ZipFile
from datetime import date,timedelta
import json
import numpy as np
import tape95 as tape
from tape95 import m
import usdc28

ROOT=m.BASE/"reports/discount162"
DAYS=tuple(str(date(2026,9,27)+timedelta(days=i)) for i in range(84))
SEC=1_000_000
STOP=85200
BUY=1.001*1.0005
SELL=.999*.9995
THRESHOLD=np.log(BUY/SELL)
VARIANTS=("directional","both")


def version():
    return dict(tape.version(),**{k:m.digest(m.BASE/k) for k in ("discount162.py","plan162.json",
        "reports/tape95/manifest.json")})


def aggregate(day,k):
    src=m.target(day,0,k,"agg",quote="USDT")
    buf=src.read_bytes()
    sha=usdc28.verify(buf,src.with_suffix(".zip.CHECKSUM").read_bytes(),src.name)
    with ZipFile(BytesIO(buf)) as z:
        m.check(z.namelist()==[src.stem+".csv"] and z.infolist()[0].file_size<1000000000,"Unexpected archive")
        with z.open(src.stem+".csv") as file:
            x=np.loadtxt(file,delimiter=",",usecols=range(7),converters={6:m.side},encoding="bytes",ndmin=2)
    ids,px,qty,first,last,t,sell=x.T
    t-=m.stamp(day)*1000
    m.check(len(t) and t[0]>=0 and t[-1]<86400*SEC and np.isfinite(x).all() and (np.diff(t)>=0).all() and
            (qty>0).all() and (px>0).all() and (np.diff(ids)==1).all() and (last>=first).all() and
            (first[1:]==last[:-1]+1).all() and (t==t.astype(np.int64)).all(),"Bad aggTrades "+src.name)
    ix=(t.astype(np.int64)//SEC)*2+sell.astype(np.int64)
    def bins(values):
        return np.bincount(ix,weights=values,minlength=2*86400).reshape(-1,2)
    return np.stack((bins(px*qty),bins(qty)),axis=-1),dict(sha=sha,n=len(x),first=int(first[0]),last=int(last[-1]))


def prints(book):
    out=[]
    for i,side in enumerate((book.buy,book.sell)):
        idx=side.times//SEC
        values=(side.amount,side.other) if not i else (side.other,side.amount)
        out.append(np.stack([np.bincount(idx,weights=np.diff(v),minlength=86400)/1e8 for v in values],axis=-1))
    return np.stack(out,axis=1)


def logpx(x):
    return np.log(np.divide(x[...,0],x[...,1],out=np.full(x.shape[:-1],np.nan),where=x[...,1]>0))


def rolling(x):
    # Accumulate within each window, without cancellation on quiet symbols.
    return np.lib.stride_tricks.sliding_window_view(x,10,axis=0).sum(-1)


def reference(values):
    out=np.full_like(values,np.nan)
    for k in range(values.shape[1]):
        peers=np.delete(values,k,axis=1)
        n=np.isfinite(peers).sum(1)
        order=np.sort(peers,axis=1)
        ok=np.flatnonzero(n>=3)
        out[ok,k]=(order[ok,(n[ok]-1)//2]+order[ok,n[ok]//2])/2
    return out


def evaluate(c,u):
    # Inputs end at STOP-1 inclusive, with second 0 at midnight.
    m.check(c.shape==u.shape and c.shape[1:]==(8,2,2) and len(c)>=10,"Bad time grid")
    ca=c.sum(2)
    ua=u.sum(2)
    ref=reference(logpx(rolling(ca))-logpx(rolling(ua)))
    out={}
    for name in VARIANTS:
        pc,pu=(logpx(c[9:,:,0]),logpx(u[9:,:,1])) if name=="directional" else (logpx(ca[9:]),logpx(ua[9:]))
        fair=ref+pu
        gap=fair-pc
        ok=gap>THRESHOLD
        at=np.flatnonzero(ok.any(1))
        event=None
        if at.size:
            i=at[0]
            k=int(np.argmax(np.where(ok[i],gap[i],-np.inf)))
            event=dict(at=int(i)+10,asset=m.ASSETS[k],gap=float(gap[i,k]),fair=float(np.exp(fair[i,k])),
                       usdc=float(np.exp(pc[i,k])),usdt=float(np.exp(pu[i,k])),reference=float(ref[i,k]))
        out[name]=dict(valid=int(np.isfinite(gap).sum()),ten=int((gap>.001).sum()),hits=int(ok.sum()),
                       clocks=len(at),maximum=float(np.nanmax(gap)) if np.isfinite(gap).any() else None,event=event)
    return out


def build(job):
    day,sources,code=job
    path=ROOT/(day+".json")
    if path.exists():
        saved=json.loads(path.read_text())
        if saved["code"]==code and saved["sources"]==sources:
            return saved
    c=[]
    u=[]
    checks={}
    for k in m.ASSETS:
        book=tape.read(tape.path(day,k),day,k,sources[k])
        matrix,checks[k]=aggregate(day,k)
        c.append(prints(book)[:STOP])
        u.append(matrix[:STOP])
    summary=evaluate(np.stack(c,axis=1),np.stack(u,axis=1))
    result=dict(day=day,code=code,sources=sources,checks=checks,summary=summary)
    m.atomic(path,json.dumps(result,allow_nan=False))
    return result


def run():
    code=version()
    known=tape.manifest()
    ROOT.mkdir(exist_ok=True,parents=True)
    jobs=[(d,{k:known[tape.path(d,k).name] for k in m.ASSETS},code) for d in DAYS]
    rows={}
    with ProcessPoolExecutor(4,initializer=m.lower_priority) as pool:
        for future in as_completed([pool.submit(build,j) for j in jobs]):
            row=future.result()
            rows[row["day"]]=row
            if len(rows)%10==0:
                print(len(rows),flush=True)
    for x,y in zip(DAYS,DAYS[1:]):
        for k in m.ASSETS:
            m.check(rows[x]["checks"][k]["last"]+1==rows[y]["checks"][k]["first"],"Overnight gap")
    m.check(version()==code and sorted(rows)==list(DAYS),"Input drift")
    info=dict(code=code,days={d:m.digest(ROOT/(d+".json")) for d in DAYS})
    m.atomic(ROOT/"input.json",json.dumps(info,indent=2))
    for arm in VARIANTS:
        sample=[r["summary"][arm] for r in rows.values()]
        print(arm,[sum(x[key] for x in sample) for key in ("valid","ten","hits","clocks")],
              sum(bool(x["event"]) for x in sample),max(x["maximum"] for x in sample))


if __name__=="__main__":
    m.lower_priority()
    run()
