"""Spot BTC demand and opposing perpetual sales. Closed bars with one full minute embargo."""
from pathlib import Path
import json
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
import futures46 as futures
import minute_spot
import shocks103 as s
from shocks103 import m,a,o
from report import save_csv

ROOT=m.BASE/"reports/pressure112"
FIRST="2024-05-01"
END="2026-12-01"
OLDER=s.dates(FIRST,s.START)
TEST=s.dates(s.START,END)
DAYS=OLDER+TEST
ARMS=("opposing","spot","aligned")
MINUTES=np.arange(0,1171,5,dtype=np.int64)
LOOKBACK=1455


def inputs():
    return {f:m.digest(m.BASE/f) for f in ("plan112.json","pressure112.py","futures46.py",
            "minute_spot.py","usdc28.py","data/futures46/manifest.json")}


def load_inputs():
    manifest=a.ready94.load(futures.ROOT/"manifest.json")
    m.check([q["month"] for q in manifest["files"]]==list(futures.MONTHS) and
            manifest["base"]==futures.BASE,"Missing futures records")
    spot=[]
    perp=[]
    hashes={}
    for month,info in zip(futures.MONTHS,manifest["files"],strict=True):
        deriv,check=futures.read(month)
        cash=minute_spot.read("BTC",month)
        m.check(check==info and cash.shape==deriv.shape and np.isfinite(cash).all(),"Input mismatch")
        spot.append(cash[:,[3,5,7]])
        perp.append(deriv[:,[5,7]])
        hashes[month]=m.digest(minute_spot.ROOT/f"BTCUSDT-1m-{month}.zip")
    values=np.column_stack((np.concatenate(spot),np.concatenate(perp)))
    m.check(values.shape==((30+len(DAYS))*1440,5) and np.isfinite(values).all() and
        (values[:,0]>0).all() and (values[:,1:]>=0).all() and
        (values[:,1]>=values[:,2]).all() and (values[:,3]>=values[:,4]).all(),"Bad market panel")
    return values,hashes


def grid(x,end):
    """end is the exclusive index of the last available history, one minute before decision."""
    m.check(end.min()>=LOOKBACK and end.max()<=len(x),"Missing warmup")
    close,quote,buy,perp,pbuy=x.T
    def total(values,n,skip=0):
        return sliding_window_view(values,n).sum(-1)[end-skip-n]
    current=close[end-1]
    move=current/close[end-16]-1
    hour=current/close[end-61]-1
    spot=total(quote,15)
    future=total(perp,15)
    prior=total(quote,1440,15)/96
    def ratio(u,v):
        return np.divide(u,v,out=np.zeros_like(v,dtype=float),where=v>0)
    fraction=ratio(total(buy,15),spot)
    opposition=ratio(total(pbuy,15),future)
    valid=total((quote>0)&(perp>0),61)==61
    active=valid&(current>=1.003*close[end-16])&(hour>0)&(fraction>=.55)&(spot>prior)
    return dict(spot=active,opposing=active&(opposition<.5),aligned=active&(opposition>=.5)),(
            move,hour,spot,prior,fraction,opposition,valid)


def direct(prefix):
    m.check(prefix.shape==(LOOKBACK,5),"Insufficient history")
    close,spot,buy,future,pbuy=prefix.T
    if np.any(spot[-61:]<=0) or np.any(future[-61:]<=0):
        return ()
    last=spot[-15:].sum()
    if (close[-1]<1.003*close[-16] or close[-1]<=close[-61] or buy[-15:].sum()/last<.55
            or last<=spot[:-15].reshape(96,15).sum(1).mean()):
        return ()
    return ("spot","opposing" if pbuy[-15:].sum()/future[-15:].sum()<.5 else "aligned")


def select(x,offset):
    end=offset+MINUTES-1
    mask,stats=grid(x,end)
    found={}
    for arm in ARMS:
        hits=np.flatnonzero(mask[arm])
        if len(hits):
            found[arm]=int(MINUTES[hits[0]])
    # Rebuild the first decisions directly from the truncated input. Include non-events.
    check={}
    for t,i in zip(MINUTES,end,strict=True):
        for arm in direct(x[i-LOOKBACK:i]):
            check.setdefault(arm,int(t))
        if len(check)==3:
            break
    m.check(found==check,"Clock or selection mismatch")
    rows=[[arm,t,*[float(v[t//5]) for v in stats[:-1]]] for arm,t in found.items()]
    return found,rows,int((~stats[-1]).sum())


def run():
    code=inputs()
    values,hashes=load_inputs()
    ROOT.mkdir(exist_ok=True,parents=True)
    daily={}
    ledger=[]
    unavailable=0
    for i,day in enumerate(DAYS):
        start=(30+i)*1440
        # The last minute at 19:29 UTC is intentionally excluded.
        left=start-LOOKBACK-1
        found,rows,gaps=select(values[left:start+1170-1],start-left)
        daily[day]=found
        ledger.extend([[day,*row] for row in rows])
        unavailable+=gaps
    m.check(code==inputs() and len(OLDER)==424 and len(TEST)==520 and o.f.END==1410,"Calendar changed")
    path=ROOT/"decisions.csv"
    save_csv(path,"day arm minute move15 move60 spot_quote15 prior_mean15 spot_share futures_share",ledger)
    result=dict(inputs=code,spot_archives=hashes,decisions=daily,table=m.digest(path),unavailable=unavailable)
    target=ROOT/"signals.json"
    if target.exists():
        m.check(a.ready94.load(target)==result,"Changed signals")
    else:
        m.atomic(target,json.dumps(result,indent=2,allow_nan=False))
    for label,days in (("earlier",OLDER),("later",TEST)):
        print(label,len(days),{k:sum(k in daily[d] for d in days) for k in ARMS})
    print("Unavailable slots",unavailable)


def load():
    info=a.ready94.load(ROOT/"signals.json")
    m.check(info["inputs"]==inputs() and info["table"]==m.digest(ROOT/"decisions.csv") and
            list(info["decisions"])==list(DAYS),"Unverified signals")
    for period,h in info["spot_archives"].items():
        m.check(h==m.digest(minute_spot.ROOT/f"BTCUSDT-1m-{period}.zip"),"Spot candles changed")
    return info["decisions"]


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"pressure112.lock") as locked:
        if locked:
            run()
