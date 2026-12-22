"""Bounded rolling public spot history for the frozen 157 entry screen."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import numpy as np
import observe105 as w
from observe105 import m,ASSETS,MINUTE,STEP
from market import utc
from regime157 import HISTORY,features

ROOT=m.BASE/"data/forward160"
OUT=m.BASE/"reports/forward160"
CACHE=ROOT/"context.npz"
PERIOD=720*MINUTE
STOP=ROOT/"stop"
PAUSE=m.BASE/"data/paper-runtime/paused"


def signature(at,x):
    m.check(at%STEP==0 and x.shape==(HISTORY,len(ASSETS),8) and np.isfinite(x).all(),"Invalid context")
    return sha256(str(at).encode()+np.ascontiguousarray(x,dtype="<f8").tobytes()).hexdigest()


def read(path=CACHE):
    with np.load(path,allow_pickle=False) as data:
        at,x=int(data["at"].item()),data["panel"]
        m.check(signature(at,x)==data["sha"].item(),"Cache changed")
        return at,x


def recent(asset,start,at,get):
    m.check(asset in ASSETS and start%MINUTE==0 and at%STEP==0 and start<at,"Unexpected symbol or clock")
    out=[]
    while start<at:
        m.check(not STOP.exists() and not PAUSE.exists(),"Paused")
        stop=min(at,start+1000*MINUTE)
        rows=get("klines",symbol=asset+"USDT",interval="1m",startTime=start,endTime=stop-1,
                 limit=(stop-start)//MINUTE)
        out.append(w.feed.minute_rows(rows,start,stop))
        start=stop
    return np.concatenate(out)


def panel(at,prior=None,get=w.feed.get):
    start=at-HISTORY*MINUTE
    keep=None
    if prior:
        end,old=prior
        m.check(end<=at and end%STEP==0 and old.shape==(HISTORY,len(ASSETS),8),"Invalid prior context")
        if end==at:
            return old
        if start<end:
            keep=old[-((end-start)//MINUTE):]
            start=end
    with ThreadPoolExecutor(4) as pool:
        block=np.stack(list(pool.map(lambda k:recent(k,start,at,get),ASSETS)),axis=1)
    result=np.concatenate((keep,block)) if keep is not None else block
    signature(at,result)
    return result


def prime():
    now=w.feed.server_time()
    at=(now-5000)//STEP*STEP
    old=read() if CACHE.exists() else None
    data=panel(at,old)
    ROOT.mkdir(exist_ok=True,parents=True)
    tmp=CACHE.with_suffix(".tmp")
    with tmp.open("wb") as file:
        np.savez_compressed(file,panel=data,at=at,sha=signature(at,data))
    m.check(read(tmp)[0]==at,"Cache write failed")
    tmp.replace(CACHE)
    return at


def predict(panel,k,model):
    values=features(panel,k)
    def score(key):
        reg=model[key]
        return float(reg["coef"][0]+((values-reg["mean"])/reg["sd"])@reg["coef"][1:])
    value=score("value")
    prob=float(1/(1+np.exp(-np.clip(score("win"),-40,40))))
    m.check(np.isfinite([prob,value]).all(),"Invalid prediction")
    return dict(features=values.tolist(),probability=prob,value=value,take=value>0)


if __name__=="__main__":
    m.lower_priority()
    m.check(not STOP.exists() and not PAUSE.exists(),"Paused")
    with m.single_instance(m.BASE/"data/forward160-prime.lock") as locked:
        m.check(locked,"Refresh already running")
        print(utc(prime()),CACHE.stat().st_size)
