"""Causal inputs for a separate continuous paper experiment. No account access."""
import os
if __name__ in ("__main__","__mp_main__"):
    for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[k]="1"
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from market import STEP,stamp,utc
from minute_spot import read,EXCLUDED,START
from models26 import inputs,lower_priority
from partial26 import FOLDER,MONTH,DATES
from report import atomic
from spot_archive import ASSETS,months,DAY,following

ROOT = Path("data/periodic27")
LOOKBACK = 96
HORIZONS = (4,16,48,96)
NAMES = ("r15","r60","r240","r720","r1440","ema12","ema26","macd","macd_gap","rsi14",
         "atr14","stochastic14","bollinger_z","bollinger_width","range24h","vol4h",
         "volume","relative_volume","volume_trend","buy_share","flow_hour","flow_4h",
         "obv_4h","weighted_price","trades","relative_trades","btc_hour","btc_day",
         "breadth","relative_4h","dispersion","asset")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def aggregate(panel):
    # One row per 15-minute interval. Fill columns are NEVER passed to the indicators.
    x = panel.reshape(len(ASSETS),-1,15,8)
    closed = np.stack((x[:,:,0,0],x[:,:,:,1].max(2),x[:,:,:,2].min(2),x[:,:,-1,3],
                       x[:,:,:,5].sum(2),x[:,:,:,7].sum(2),x[:,:,:,6].sum(2)),axis=-1)
    fills = np.stack([np.stack((x[:,:,d,0],x[:,:,d-1,5],x[:,:,d,5]),axis=-1)
                      for d in (1,3)],axis=2)
    return closed.transpose(1,0,2),fills.transpose(1,0,2,3)


def panel(job):
    month,bad = job
    if month==MONTH:
        with np.load(FOLDER/(MONTH+".npz"),allow_pickle=False) as a:
            if tuple(a["assets"])!=ASSETS or tuple(a["dates"])!=DATES:
                raise ValueError("Wrong interim archive")
            raw = a["values"].reshape(len(ASSETS),-1,8)
    else:
        raw = np.stack([read(a,month) for a in ASSETS])
    closed,fills = aggregate(raw)
    times = stamp(month+"-01")+np.arange(len(closed),dtype=np.int64)*STEP
    keep = ~np.isin(times//DAY*DAY,list(bad))
    if not np.isfinite(closed[keep]).all() or not np.isfinite(fills[keep]).all():
        raise ValueError("Missing candles")
    return times[keep],closed[keep],fills[keep]


def ratio(num,den,default=0.):
    return np.divide(num,den,out=np.full_like(num,default,dtype=float),where=den>0)


def indicators(bars):
    """Return one vector per asset for each window of 96 completed candles."""
    if len(bars)<LOOKBACK or bars.shape[1:]!=(len(ASSETS),7) or not np.isfinite(bars).all():
        raise ValueError("Invalid history")
    op,h,l,c,v,buy,trades = (bars[:,:,i] for i in range(7))
    if (np.any(l<=0) or np.any(l>np.minimum(op,c)) or np.any(h<np.maximum(op,c))
            or np.any(v<0) or np.any(buy<0) or np.any(buy>v+1e-6) or np.any(trades<0)):
        raise ValueError("Invalid OHLC or volume")
    def last(a):
        return a[LOOKBACK-1:]
    def window(a,n,offset=0):
        return sliding_window_view(a,n,axis=0)[LOOKBACK-n-offset:len(a)-n+1-offset]
    def total(a,n):
        return window(a,n).sum(-1)
    def ema(a,n):
        # A finite, normalized exponential window keeps live and offline inputs identical.
        weights = (1-2/(n+1))**np.arange(63,-1,-1)
        return sliding_window_view(a,64,axis=0)@(weights/weights.sum())
    def common(a):
        return np.broadcast_to(a,price.shape)
    price = last(c)
    returns = [np.log(price/window(op,n)[:,:,0]) for n in (1,4,16,48,96)]
    ema12,ema26 = ema(c,12),ema(c,26)
    macd = ema12-ema26
    weights = .8**np.arange(8,-1,-1)
    signal = sliding_window_view(macd,9,axis=0)@(weights/weights.sum())
    m = len(price)
    delta = np.diff(c,axis=0,prepend=c[:1])
    rsi = ratio(total(np.maximum(delta,0),14),total(np.abs(delta),14),.5)
    prev = np.vstack([c[:1],c[:-1]])
    tr = np.maximum(h,prev)-np.minimum(l,prev)
    high,low = window(h,14).max(-1),window(l,14).min(-1)
    mean = window(c,20).mean(-1)
    sd = window(c,20).std(-1)
    v16 = total(v,16)
    typical = (h+l+c)/3
    cols = [*returns,price/ema12[-m:]-1,price/ema26[-m:]-1,macd[-m:]/price,
            (macd[-m:]-signal[-m:])/price,rsi,total(tr,14)/14/price,
            ratio(price-low,high-low,.5),ratio(price-mean,sd),sd/mean,
            np.log(window(h,96).max(-1)/window(l,96).min(-1)),window(np.log(c/op),16).std(-1),
            np.log1p(last(v)),ratio(last(v),v16),ratio(total(v,4),total(v,96)),
            ratio(last(buy),last(v),.5),ratio(total(buy,4),total(v,4),.5),ratio(total(buy,16),v16,.5),
            ratio(total(np.sign(delta)*v,16),v16),ratio(total(typical*v,16),price*v16,1.)-1,
            np.log1p(last(trades)),ratio(last(trades),total(trades,16)),
            common(returns[1][:,:1]),common(returns[4][:,:1]),common((returns[1]>0).mean(1,keepdims=True)),
            returns[2]-np.median(returns[2],axis=1,keepdims=True),
            common(returns[2].std(1,keepdims=True)),common(np.arange(len(ASSETS)))]
    result = np.stack(cols,axis=2).astype(np.float32)
    if not np.isfinite(result).all() or result.shape!=(m,len(ASSETS),len(NAMES)):
        raise ValueError("Invalid features")
    return result


def targets(fills):
    """Blended forward return at delayed opens. A forecast does not impose an exit time."""
    n = len(fills)-max(HORIZONS)
    price = fills[:,:,0,0]
    traded = fills[:,:,0,2]>0
    out = np.full(price.shape,np.nan)
    if n>0:
        label = np.mean([price[k:k+n]/price[:n]-1 for k in HORIZONS],axis=0)
        ok = traded[:n]&np.logical_and.reduce([traded[k:k+n] for k in HORIZONS])
        out[:n] = np.where(ok,10000*label,np.nan)
    return out


def build():
    lower_priority()
    ROOT.mkdir(parents=True,exist_ok=True)
    bad = set(EXCLUDED)|set(inputs()[1])
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        blocks = list(pool.map(panel,[(m,bad) for m in months(START,following(MONTH))]))
    t,closed,fills = (np.concatenate(a) for a in zip(*blocks))
    del blocks
    expected = np.arange(stamp(START+"-01"),stamp(DATES[-1])+DAY,STEP,dtype=np.int64)
    if not np.array_equal(t,expected[~np.isin(expected//DAY*DAY,list(bad))]):
        raise ValueError("Unexpected or non-monotone observation times")
    x = np.full((len(t),len(ASSETS),len(NAMES)),np.nan,np.float32)
    y = np.full(x.shape[:2],np.nan)
    for ids in np.split(np.arange(len(t)),np.flatnonzero(np.diff(t)!=STEP)+1):
        if len(ids)<=LOOKBACK:
            continue
        # At time t, the bar beginning at t has not yet been observed.
        for i in range(LOOKBACK,len(ids),4096):
            part = ids[i:i+4096]
            x[part] = indicators(closed[part[0]-LOOKBACK:part[-1]])
        y[ids] = targets(fills[ids])
    if digest(Path(__file__))!=SOURCE:
        raise ValueError("Source changed during construction")
    path = ROOT/"history.npz"
    with path.with_suffix(".part").open("wb") as file:
        marks = np.vstack([np.full(len(ASSETS),np.nan),closed[:-1,:,3]])
        marks[1:][np.diff(t)!=STEP] = np.nan
        np.savez(file,t=t,x=x,y=y,fills=fills,marks=marks,names=NAMES)
    os.replace(path.with_suffix(".part"),path)
    atomic(ROOT/"history.json",json.dumps(dict(sha=digest(path),code=SOURCE,bad=sorted(bad),
           assets=ASSETS,first=utc(t[0]),last=utc(t[-1]),rows=len(t)),indent=2))
    print(len(t),utc(t[-1]),"verified",flush=True)


SOURCE = digest(Path(__file__))
if __name__=="__main__":
    build()
