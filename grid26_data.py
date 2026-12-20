"""Causal quarter-hour cross-section of all eight assets, plus separate replay labels."""
import os
if __name__ in ("__main__","__mp_main__"):
    for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[k]="1"
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from waves26 import (ASSETS,EXCLUDED,START,END,inputs,prepare_month,months,DAY,utc,
                     swing,FRICTION,CAPITAL,lower_priority,MINUTE)
from report import atomic

ROOT = Path("data/grid26")
SLOTS = np.arange(120,1200,15)
NAMES = ("r5","r15","r30","r60","r120","range15","range120","volatility",
         "position","vwap","turnover","activity","flow5","flow30","volume","btc15",
         "btc120","median15","breadth","relative","dispersion","sin","cos","asset")


def describe(raw,slots):
    """Each slot is the first unavailable minute. Never inspect a later fill."""
    i = slots[:,None]+np.arange(-120,0)
    if i.min()<0 or i.max()>=raw.shape[1]:
        raise ValueError("Invalid history")
    # Shape [asset, slot, minute]. Collapse the time axis before cross-asset comparisons.
    def field(n):
        return raw[:,:,n][:,i]
    c,op,hi,lo,base,q,trades,taker = [field(n) for n in (3,0,1,2,4,5,6,7)]
    last = c[:,:,-1]
    returns = [np.log(last/op[:,:,-n]) for n in (5,15,30,60,120)]
    def total(x,n):
        return x[:,:,-n:].sum(2)
    def ratio(a,b,default):
        return np.divide(a,b,out=np.full_like(a,default),where=b>0)
    high,low = hi.max(2),lo.min(2)
    r = returns[1]
    def common(a):
        return np.broadcast_to(a,r.shape)
    angle = slots*2*np.pi/1440
    fields = [*returns,np.log(hi[:,:,-15:].max(2)/lo[:,:,-15:].min(2)),np.log(high/low),
              np.log(c/op).std(2),ratio(last-low,high-low,.5),
              ratio(last*total(base,120),total(q,120),1.)-1,
              ratio(total(q,15),total(q,120),0.),ratio(total(trades,15),total(trades,120),0.),
              ratio(total(taker,5),total(q,5),.5),ratio(total(taker,30),total(q,30),.5),
              np.log1p(total(q,15)),common(r[0]),common(returns[-1][0]),common(np.median(r,axis=0)),
              common((r>0).mean(0)),returns[-1]-np.median(returns[-1],axis=0),common(r.std(0)),
              common(np.sin(angle)),common(np.cos(angle)),common(np.arange(len(ASSETS))[:,None])]
    result = np.stack(fields,axis=2).transpose(1,0,2).reshape(-1,len(NAMES))
    if not np.isfinite(result).all():
        raise ValueError("Incomplete observation")
    return result.astype(np.float32)


def month_data(job):
    start,panel,days = prepare_month(job)
    features,outcomes = [],[]
    for day,_ in days:
        raw = panel[:,(day-start)//DAY]
        features.append(describe(raw,SLOTS))
        for t in SLOTS:
            for a in range(len(ASSETS)):
                trades,_,_ = swing(raw,[(int(t)-1,a)],FRICTION["base"],CAPITAL,0)
                if not trades:
                    outcomes.append([day,int(t),a,0,0,0,0,0,0])
                    continue
                _,_,entry,_,end,_,cost,_,gross,net,part = trades[0]
                if not t<entry<end<1440:
                    raise ValueError("Outcome crossed UTC boundary")
                outcomes.append([day,int(t),a,end,cost,net,gross,part,10000*net/cost])
    path = ROOT/(job[0]+".npz")
    with path.with_suffix(".part").open("wb") as file:
        np.savez_compressed(file,x=np.vstack(features),labels=outcomes,names=NAMES,
                            source=sha256(panel.tobytes()).hexdigest())
    os.replace(path.with_suffix(".part"),path)
    return job[0],len(outcomes),sha256(path.read_bytes()).hexdigest()


def fingerprint():
    return {f:sha256(Path(f).read_bytes()).hexdigest() for f in
            ("grid26_data.py","waves26.py","ws_minutes.py","partial26.py","minute_spot.py","liquidity.py","ws_paper.py")}


def build():
    lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    _,disputed = inputs()
    bad = set(EXCLUDED)|set(disputed)
    info = dict(files={},code=fingerprint(),bad=sorted(bad),assets=ASSETS)
    total = 0
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        for m,n,h in pool.map(month_data,[(m,bad) for m in months(START,END)]):
            info["files"][m] = h
            total+=n
            if m.endswith("-12"):
                print(m,total,flush=True)
    if info["code"]!=fingerprint():
        raise ValueError("Sources changed during build")
    atomic(ROOT/"manifest.json",json.dumps(info,indent=2))


if __name__=="__main__":
    build()
