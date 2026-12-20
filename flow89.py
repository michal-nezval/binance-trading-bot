"""Causal multi-market minute trajectories. Input rows end before each decision."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
from intraday40 import (ASSETS,PLAN,DAY,LAST,END,FIELDS,tether,circle,digest,atomic,lower_priority,
                        stamp,months,following)
from walk40 import dataset,verify
from universe88 import CACHE as LABELS,OUT as SOURCE,SCENARIOS,check

OUT = Path("reports/flow89")
CACHE = Path("data/flow89")
SPEC = json.loads(Path("plan89.json").read_text())
WINDOWS = SPEC["windows"]
METRICS = ("return","efficiency","pressure","turnover","recovery","pullback","active")
KEYS = [q+"_"+v for q in ("usdc","usdt") for v in METRICS]+["delta_r","delta_flow","peer_usdc","peer_usdt"]
EXTRA = tuple([f"{key}_{w}" for w in WINDOWS for key in KEYS]+["relative_basis"])


def metrics(x):
    op = x[:,0,:,0]
    close = x[:,-1,:,3]
    path = np.diff(np.log(x[:,:,:,3]),axis=1,prepend=np.log(op[:,None,:]))
    total = x[:,:,:,5].sum(1)
    ret = np.log(close/op)
    efficiency = ret/np.maximum(np.abs(path).sum(1),1e-10)
    pressure = (2*x[:,:,:,7].sum(1)-total)/np.maximum(total,1e-10)
    return ret,efficiency,pressure,np.log1p(total),np.log(close/x[:,:,:,2].min(1)),np.log(close/x[:,:,:,1].max(1)),(x[:,:,:,6]>0).mean(1)


def trajectory(left,right,times):
    if (left.shape!=right.shape or left.shape[1:]!=(len(ASSETS),8) or times.min()<max(WINDOWS)
            or times.max()>len(left) or not np.all(np.diff(times)>0)):
        raise ValueError("Invalid timeline")
    values = []
    for w in WINDOWS:
        idx = times[:,None]-np.arange(w,0,-1)
        a = metrics(left[idx])
        b = metrics(right[idx])
        values.extend([*a,*b,a[0]-b[0],a[2]-b[2],a[0]-np.median(a[0],1,keepdims=True),
                       b[0]-np.median(b[0],1,keepdims=True)])
    basis = np.log(left[times-1,:,3]/right[times-1,:,3])
    values.append(basis-np.median(basis,axis=1,keepdims=True))
    result = np.stack(values,axis=-1).astype(np.float32)
    if not np.isfinite(result).all() or result.shape!=(len(times),len(ASSETS),len(EXTRA)):
        raise ValueError("Bad features")
    return result


def build(job):
    lower_priority()
    m,prev = job
    begin = stamp(m+"-01")
    n = (stamp(following(m)+"-01")-begin)//DAY
    warm = int(prev is None)
    times = (np.arange(warm,n)[:,None]*1440+np.arange(LAST)*15).ravel()
    panels,hashes = [],[]
    for load in (circle,tether):
        x = np.stack([load(a,m) for a in ASSETS],axis=1)
        if prev:
            prior = np.stack([load(a,prev)[-max(WINDOWS):] for a in ASSETS],axis=1)
            x = np.concatenate((prior,x))
        hashes.append(sha256(x.tobytes()).hexdigest())
        panels.append(x)
    if prev:
        times += max(WINDOWS)
    return trajectory(*panels,times).reshape(n-warm,LAST,len(ASSETS),len(EXTRA)),hashes


def targets():
    check(digest(SOURCE/"result.json")==SPEC["parent"],"Changed evidence")
    info = json.loads((SOURCE/"data.json").read_text())
    check(digest(SOURCE/"data.json")==json.loads((SOURCE/"result.json").read_text())["files"]["data.json"],
          "Changed labels")
    path = LABELS/"outcomes.npz"
    check(digest(path)==info["sha"] and tuple(info["assets"])==ASSETS and info["spec"]["tickets"]==[125,1000],
          "Changed ticket order")
    with np.load(path,allow_pickle=False) as data:
        return data["t"],data["net"][...,info["scenarios"].index("normal")]


def main():
    lower_priority()
    CACHE.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    t,x,_ = dataset(verify(),"USDC")
    dates,y = targets()
    np.testing.assert_array_equal(t,dates)
    check(y.shape==(*x.shape[:-1],2),"Target shape mismatch")
    periods = list(months(PLAN["history"][:7],END))
    parts = []
    hashes = {}
    with ProcessPoolExecutor(max_workers=2) as pool:
        for m,(values,h) in zip(periods,pool.map(build,zip(periods,[None]+periods[:-1])),strict=True):
            parts.append(values)
            hashes[m] = h
            if len(parts)%8==0:
                print(m,flush=True)
    full = np.concatenate((x,np.concatenate(parts)),axis=-1)
    np.testing.assert_allclose(full[...,FIELDS.index("r15")],full[...,len(FIELDS)+EXTRA.index("usdc_return_15")],rtol=0,atol=1e-7)
    path = CACHE/"panel.npz"
    np.savez(path,t=t,x=full,y=y)
    code = ("plan89.json","flow89.py","walk40.py","periodic27_data.py","intraday40.py","usdc28.py","minute_spot.py")
    atomic(OUT/"data.json",json.dumps(dict(spec=SPEC,fields=FIELDS+EXTRA,sha=digest(path),labels=digest(SOURCE/"data.json"),
           markets=hashes,inputs={f:digest(Path(f)) for f in code}),indent=2))
    print(full.shape,flush=True)


if __name__=="__main__":
    main()
