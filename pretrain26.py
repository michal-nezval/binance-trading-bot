"""Transfer a four-hour candle encoder to the independent book-fill study."""
import os
if __name__=="__main__":
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[key]="1"

from pathlib import Path
import csv
import json
import numpy as np

from cnn26 import init,gradient,forward,normalize,windows
from horizon_inputs26 import bars
from mass24_minutes import CACHE, COLUMNS, ASSETS, lower_priority
from minute_spot import read,START,MINUTE,EXCLUDED
from models26 import inputs,stamp,months,DAY,target
from book_models26 import digest
from report import save_csv,atomic

ROOT = Path("data/pretrain26")
PRE = Path("reports/regime26/pretraining")
SPLIT = "2026-07"
STOP = "2026-11"
SEEDS = (26001,26002,26003)
SAVES = (1,4,12,24)
WIDTH = 8
LENGTH = 30


def clips(own,btc,stops):
    """Thirty completed eight-minute candles ending no later than each signal."""
    i = stops[:,None]//WIDTH + np.arange(-LENGTH,0)
    if i.min()<0 or i.max()>=len(own):
        raise ValueError("Invalid history")
    raw = np.column_stack((own,btc[:,0]))[i]
    raw[~np.isfinite(raw).all(axis=2)] = np.nan
    return raw.astype(np.float32)


def build():
    ROOT.mkdir(parents=True,exist_ok=True)
    _,disputed = inputs()
    tail = [np.full((LENGTH,5),np.nan) for _ in ASSETS]
    for month in months(START,STOP):
        base = stamp(month+"-01")
        with np.load(CACHE/(month+".npz"),allow_pickle=False) as archive:
            if tuple(archive["columns"])!=COLUMNS:
                raise ValueError("Incompatible minute inputs")
            r = archive["rows"]
        allowed = (r[:,3]>0)&~np.isin(r[:,0].astype(np.int64)//DAY*DAY,list(disputed))
        r = r[allowed]
        if np.any(r[:,2]>=stamp(STOP+"-01")) or np.any(r[:,2]<=r[:,0]):
            raise ValueError("Invalid label cutoff")
        seq = np.empty((len(r),LENGTH,6),np.float32)
        history = []
        for i,asset in enumerate(ASSETS):
            minutes = read(asset,month)
            for d in disputed:
                start = (d-base)//MINUTE
                if 0<=start<len(minutes):
                    minutes[start:start+1440]=np.nan
            series = np.vstack((tail[i],bars(minutes,WIDTH)))
            history.append(series)
            tail[i] = series[-LENGTH:].copy()
            use = r[:,1]==i
            if use.any():
                t = (r[use,0].astype(np.int64)-base)//MINUTE + LENGTH*WIDTH
                seq[use] = clips(series,history[0],t)
        ok = np.isfinite(seq).all(axis=(1,2))
        out = ROOT/(month+".npz")
        with out.with_suffix(".part").open("wb") as file:
            np.savez_compressed(file,x=seq[ok],y=target(r[ok]),keys=r[ok,:3],
                                source=digest(Path(__file__)),minute=digest(CACHE/out.name))
        os.replace(out.with_suffix(".part"),out)
        if month.endswith("-12"):
            print("Built",month,flush=True)


def data(first,end):
    xx,yy = [],[]
    for month in months(first,end):
        path = ROOT/(month+".npz")
        with np.load(path,allow_pickle=False) as a:
            if (a["source"].item()!=digest(Path(__file__)) or a["minute"].item()!=digest(CACHE/path.name)
                    or np.any(a["keys"][:,2]>=stamp(end+"-01"))):
                raise ValueError("Rebuild pretraining cache")
            xx.append(a["x"])
            yy.append(a["y"])
    return np.concatenate(xx),np.concatenate(yy)


def train():
    PRE.mkdir(parents=True,exist_ok=True)
    x,y = data(START,SPLIT)
    v,truth = data(SPLIT,STOP)
    center,scale = x.mean(axis=(0,1),dtype=np.float64),x.std(axis=(0,1),dtype=np.float64)
    scale = np.maximum(scale,1e-6)
    mean,sd = y.mean(),y.std()
    x = normalize(x,center,scale).astype(np.float32)
    test = windows(normalize(v,center,scale).astype(np.float32))
    scaled = ((y-mean)/sd).astype(np.float32)
    print("Pretrain",len(x),"validate",len(v),flush=True)
    forecasts = {k:[] for k in SAVES}
    weights = dict(center=center,scale=scale,avg=mean,sd=sd)
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        params = [p.astype(np.float32) for p in init(test.shape[-1],seed)]
        m,s = [[np.zeros_like(p) for p in params] for _ in range(2)]
        step = 0
        for epoch in range(1,max(SAVES)+1):
            order = rng.permutation(len(x))
            for n in range(0,len(order),512):
                step+=1
                ids = order[n:n+512]
                gradients = gradient(windows(x[ids]),scaled[ids],params)
                for j,g in enumerate(gradients):
                    m[j] = .9*m[j]+.1*g
                    s[j] = .999*s[j]+.001*g*g
                    params[j] -= .002*(m[j]/(1-.9**step))/(np.sqrt(s[j]/(1-.999**step))+1e-8)
            if epoch in SAVES:
                pred = mean+sd*forward(test,params)[0]
                forecasts[epoch].append(pred)
                for j,p in enumerate(params):
                    weights[f"{epoch}_{seed}_{j}"] = p.copy()
                print("seed",seed,"epochs",epoch,"validation error",
                      round(np.sqrt(np.mean((pred-truth)**2)),3),flush=True)
    results = [[0,np.sqrt(np.mean((mean-truth)**2))]]
    for epoch,values in forecasts.items():
        results.append([epoch,np.sqrt(np.mean((np.mean(values,axis=0)-truth)**2))])
    best = min(results[1:],key=lambda row:row[1])[0]
    save_csv(PRE/"validation.csv","epochs rmse_bps",results)
    np.savez_compressed(PRE/"weights.npz",best=best,**weights)
    atomic(PRE/"manifest.json",json.dumps(dict(train=len(x),validation=len(v),split=SPLIT,
        stop=STOP,seeds=SEEDS,best=best,source=digest(Path(__file__)),
        files={month:digest(ROOT/(month+".npz")) for month in months(START,STOP)}),indent=2))


if __name__=="__main__":
    lower_priority()
    build()
    train()
