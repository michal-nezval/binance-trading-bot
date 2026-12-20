"""Causal cross-market and same-time volume features for fixed rebound candidates."""
from hashlib import sha256
from pathlib import Path
import os

import numpy as np

from market import stamp
from mass24_minutes import ASSETS, CACHE, COLUMNS, fingerprint, lower_priority
from minute_spot import START, END, read, MINUTE
from models26 import inputs
from spot_archive import DAY, months, following

OUT = Path("data/mass24/cross-v1")
CORR = ("btc_corr120","alt_corr120","peer_return15","peer_down15","relative_return15")
VOLUME = ("turnover_log_ratio","count_log_ratio","turnover_z","count_z","buy_share_diff")
SPAN = 28
N = DAY // MINUTE
TAIL = SPAN*N+121


def corr(a,b):
    a = a - a.mean(axis=1,keepdims=True)
    b = b - b.mean(axis=1,keepdims=True)
    den = np.sqrt((a*a).sum(axis=1)*(b*b).sum(axis=1))
    return np.divide((a*b).sum(axis=1),den,out=np.zeros_like(den),where=den>0)


def market_features(closes, stops, assets):
    """Stops point at the first unobserved minute. Asset zero is BTC."""
    data = closes[stops[:,None]+np.arange(-121,0)]
    ret = np.diff(np.log(data),axis=1)
    i = np.arange(len(assets))
    own = ret[i,:,assets]
    included = (np.arange(closes.shape[1])[None,:]!=assets[:,None])
    included[:,0] = False
    size = included.sum(axis=1)
    peers = (ret*included[:,None,:]).sum(axis=2)/size[:,None]
    change = np.log(data[:,-1]/data[:,-16])
    index = (change*included).sum(axis=1)/size
    down = ((change<0)&included).sum(axis=1)/size
    btc = corr(own,ret[:,:,0])
    btc[assets==0] = 0.  # BTC has no external BTC reference.
    result = np.column_stack((btc,corr(own,peers),100*index,down,100*(change[i,assets]-index)))
    result[~np.isfinite(data).all(axis=(1,2))] = np.nan
    return result


def rolling_totals(amounts):
    """15 fully completed minutes, never substitute zeros for an invalid window."""
    out = np.zeros((len(amounts)+1,*amounts.shape[1:]))
    np.cumsum(np.nan_to_num(amounts),axis=0,out=out[1:])
    out[15:] = out[15:]-out[:-15]
    out[:15] = np.nan
    missing = np.r_[0,np.cumsum(~np.isfinite(amounts).all(axis=(1,2)))]
    out[np.flatnonzero(missing[15:]!=missing[:-15])+15] = np.nan
    return out


def volume_features(totals, stops, assets):
    """Estimate a 28-day seasonal baseline ending yesterday. Use at least 20 valid days."""
    current = totals[stops,assets]
    prior = totals[stops[:,None]-N*np.arange(1,SPAN+1),assets[:,None]]
    good = np.isfinite(prior).all(axis=2)&(prior[:,:,0]>0)&(prior[:,:,1]>0)
    valid = (good.sum(axis=1)>=20)&(current[:,0]>0)&(current[:,1]>0)
    result = np.full((len(current),len(VOLUME)),np.nan)
    if not valid.any():
        return result
    prior[~good] = np.nan
    ref,now = prior[valid],current[valid]
    log = np.log(ref[:,:,:2])
    middle = np.nanmedian(log,axis=1)
    change = np.log(now[:,:2])-middle
    scale = 1.4826*np.nanmedian(np.abs(log-middle[:,None,:]),axis=1)
    buy = now[:,2]/now[:,0]-np.nanmedian(ref[:,:,2]/ref[:,:,0],axis=1)
    result[valid] = np.column_stack((change,np.clip(change/np.maximum(scale,.1),-10,10),buy))
    return result


def derive(panel, stops, assets):
    if len(stops)==0:
        return np.empty((0,len(CORR)+len(VOLUME)))
    if min(stops)<TAIL or max(stops)>len(panel):
        raise ValueError("Insufficient causal history")
    totals = rolling_totals(panel[:,:,1:])
    batches = []
    for j in range(0,len(stops),512):
        t,a = stops[j:j+512],assets[j:j+512]
        batches.append(np.column_stack((market_features(panel[:,:,0],t,a),volume_features(totals,t,a))))
    return np.vstack(batches)


def build():
    lower_priority()
    OUT.mkdir(parents=True,exist_ok=True)
    _,disputed = inputs()
    tail = np.full((TAIL,len(ASSETS),4),np.nan)
    for month in months(START,END):
        start = stamp(month+"-01")
        stop = stamp(following(month)+"-01")
        with np.load(CACHE/(month+".npz"),allow_pickle=False) as archive:
            if tuple(archive["columns"])!=COLUMNS or archive["digest"].item()!=fingerprint(month):
                raise ValueError("Stale minute cache: "+month)
            keys = archive["rows"][:,:2].astype(np.int64)
        current = np.stack([read(a,month)[:,[3,5,6,7]] for a in ASSETS],axis=1)
        for day in disputed:
            if start<=day<stop:
                first = (day-start)//MINUTE
                current[first:first+N] = np.nan
        panel = np.concatenate((tail,current))
        values = derive(panel,TAIL+(keys[:,0]-start)//MINUTE,keys[:,1])
        tail = panel[-TAIL:].copy()
        path = OUT/(month+".npz")
        tmp = path.with_suffix(".part")
        with tmp.open("wb") as file:
            np.savez_compressed(file,keys=keys,values=values,columns=CORR+VOLUME,
                                source=sha256(Path(__file__).read_bytes()).hexdigest())
        os.replace(tmp,path)
        print(month,len(keys),np.isfinite(values).all(axis=1).sum(),flush=True)


if __name__=="__main__":
    build()
