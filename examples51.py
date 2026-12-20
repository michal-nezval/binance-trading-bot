"""Build an example archive from causally available features and rule-based realized outcomes."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import os
import numpy as np
from intraday40 import (ASSETS,DAY,END,FIELDS,LAST,PLAN,TICKET,aggregate,atomic,digest,digest_raw,execute,
                        features,following,lower_priority,months,stamp,tether,utc)
from walk40 import load,verify,save_csv
from minute_spot import EXCLUDED

CACHE = Path("data/examples51")
OUT = Path("reports/examples51")
SPEC = json.loads(Path("plan51.json").read_text())
NAMES = FIELDS+("usdc",)
SWITCH = "2024-04"
MONTHS = tuple(months("2022-01",END))


def classify(net,residual):
    bad = (net<=-100.)|residual
    return np.where(bad,0,np.where(net>=100.,2,1)).astype(np.uint8)


def episodes(y):
    # First positive signal after at least four intervening quarters with no large win.
    wins = y==2
    start = wins.copy()
    for k in range(1,5):
        start[:,k:] &= ~wins[:,:-k]
    return start


def raw_month(m):
    if m>=SWITCH:
        with load(verify(),"USDC",m) as f:
            return f["day"],f["bars"],f["y"]
    raw = np.stack([tether(a,m) for a in ASSETS])
    bars,_ = aggregate(raw)
    vwap = np.divide(raw[:,:,5],raw[:,:,4],out=raw[:,:,0].copy(),where=raw[:,:,4]>0)
    items = np.stack((vwap,raw[:,:,7],raw[:,:,5]-raw[:,:,7],raw[:,:,3]),axis=2)
    return items.transpose(1,0,2).reshape(-1,1440,len(ASSETS),4),bars,None


def outcomes(m):
    panel,bars,control = raw_month(m)
    t = np.arange(stamp(m+"-01"),stamp(following(m)+"-01"),DAY,dtype=np.int64)
    if len(t)!=len(panel):
        raise ValueError("Incomplete dates")
    valid = ~np.isin(t,EXCLUDED)
    shape = (len(t),LAST,len(ASSETS))
    net,paid = np.zeros(shape),np.zeros(shape)
    residual = np.zeros(shape,dtype=bool)
    last = np.full(shape,-1,dtype=np.int16)
    for d,day in enumerate(panel):
        if not valid[d]:
            continue
        if not np.isfinite(day).all():
            raise ValueError("Unexplained missing input "+m)
        for i in range(LAST):
            for a in range(len(ASSETS)):
                trade = execute(day,a,i,TICKET)
                if trade is not None:
                    net[d,i,a] = 10000*trade[7]/TICKET
                    paid[d,i,a] = trade[3]
                    residual[d,i,a] = trade[5]>0
                    last[d,i,a] = trade[1]
    if control is not None:
        np.testing.assert_array_equal(control,net)
    path = CACHE/(m+".npz")
    with path.with_suffix(".part").open("wb") as file:
        np.savez_compressed(file,t=t,bars=bars,valid=valid,net=net,paid=paid,residual=residual,last=last)
    os.replace(path.with_suffix(".part"),path)
    return m,dict(sha=digest(path),source=digest_raw(panel))


def permitted(t):
    cutoff = stamp(SWITCH+"-01")
    return (~np.isin(t,EXCLUDED)&~np.isin(t-DAY,EXCLUDED)&(t!=cutoff)&(t!=stamp("2022-01-01")))


def assemble(files):
    chunks = []
    previous = None
    for m in MONTHS:
        path = CACHE/(m+".npz")
        if digest(path)!=files[m]["sha"]:
            raise ValueError("Cache mismatch")
        with np.load(path,allow_pickle=False) as f:
            bars,t = f["bars"],f["t"]
            mask = permitted(t)
            warm = int(previous is None or m==SWITCH)
            history = bars if warm else np.concatenate((previous,bars))
            # Indicators use exactly one day of history. Never compute across a missing day.
            runs = np.flatnonzero(mask)
            for indices in np.split(runs,np.where(np.diff(runs)>1)[0]+1):
                if not len(indices):
                    continue
                first,stop = indices[0]-warm,indices[-1]+2-warm
                if first<0:
                    raise ValueError("Warm-up missing")
                x = features(history[first*96:stop*96])
                code = np.full(x.shape[:-1]+(1,),int(m>=SWITCH),dtype=np.float32)
                chunks.append((t[indices],np.concatenate((x,code),axis=-1),
                               *[f[k][indices] for k in ("net","paid","residual","last")]))
            previous = bars[-96:]
    arrays = [np.concatenate(v) for v in zip(*chunks)]
    t,x,y,paid,residual,last = arrays
    expected = np.arange(stamp("2022-01-01"),stamp(END+"-01"),DAY,dtype=np.int64)
    np.testing.assert_array_equal(t,expected[permitted(expected)])
    if not np.isfinite(x).all() or x.shape!=(*y.shape,len(NAMES)):
        raise ValueError("Invalid features")
    classes = classify(y,residual)
    np.savez(CACHE/"dataset.npz",t=t,x=x,y=y,paid=paid,residual=residual,last=last,classes=classes)
    starts = episodes(classes)
    stats = []
    for label,valid in [("all",t>0),("USDT",t<stamp(SWITCH+"-01")),("USDC",t>=stamp(SWITCH+"-01")),
                        ("before_test",t<stamp("2024-12-31")),("test",t>=stamp("2025-01-01"))]:
        cls = classes[valid]
        stats.append([label,int(valid.sum()),cls.size,int((paid[valid]>0).sum()),int((cls==2).sum()),
                      int(starts[valid].sum()),int((cls==2).any((1,2)).sum()),int((cls==0).sum()),
                      int(residual[valid].sum()),int((cls==1).sum())])
    save_csv(OUT/"inventory.csv","sample days examples filled winners episodes winning_days negatives residual other",stats)
    save_csv(OUT/"winners.csv","quote decision asset last_fill amount net_bp episode_start",
             (["USDC" if m>=stamp(SWITCH+"-01") else "USDT",utc(int(m+i*900000)),ASSETS[a],
               utc(int(m+int(last[d,i,a])*60000)),paid[d,i,a],y[d,i,a],int(starts[d,i,a])]
              for d,i,a in np.argwhere(classes==2) for m in [int(t[d])]))
    print(stats,flush=True)


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    CACHE.mkdir(exist_ok=True,parents=True)
    files = {}
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        for m,info in pool.map(outcomes,MONTHS):
            files[m]=info
            print(m,flush=True)
    assemble(files)
    atomic(CACHE/"manifest.json",json.dumps(dict(files=files,dataset=digest(CACHE/"dataset.npz"),
           builder=digest(Path(__file__)),plan=digest(Path("plan51.json")),fields=NAMES),indent=2))


if __name__=="__main__":
    main()
