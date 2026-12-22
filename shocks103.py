"""First broad drawdown and first subsequent recovery. Build proposals before repricing."""
from concurrent.futures import ProcessPoolExecutor
import json
import numpy as np

import minute_spot
import spot_archive
import usdc28
import model95 as a
import train95
from market import utc
from model95 import m,o


ROOT=m.BASE/"reports/shocks103"
CACHE=m.BASE/"data/shocks103"
START,END="2025-06-29","2026-12-20"
BLOCKS={"old_usdt":("USDT","2022-01-01",START),"old_usdc":("USDC","2024-04-01",START),
        "prints":("USDC",START,END)}
DAY=86400000
BUY,SELL=o.f.rates("normal")[2:]
BREAK_EVEN=BUY/SELL-1


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan103.json","shocks103.py","spot_archive.py",
            "model95.py","train95.py",*o.CODE)}


def dates(first,end):
    return tuple(utc(t)[:10] for t in range(m.stamp(first),m.stamp(end),DAY))


def event(close,active):
    """Row i refers to the closed bar ending five minutes after i*5."""
    m.check(close.shape==active.shape and close.ndim==2 and close.shape[1]==8
            and active.dtype==bool and np.isfinite(close).all() and (close>0).all(),"Bad event panel")
    stop=min(len(close),267)
    if stop<4:
        return None
    change=close[3:stop]/close[:stop-3]-1
    eligible=(close[3:stop]<=close[:stop-3]*.97)&active[3:stop]&active[:stop-3]
    shocks=np.flatnonzero(eligible.sum(1)>=4)
    if not len(shocks):
        return None
    row=int(shocks[0])
    k=int(np.argmin(np.where(eligible[row],change[row],np.inf)))
    i=row+3
    confirmed=None
    for t in range(i+1,min(i+4,len(close))):
        rising=(close[t]/close[t-1]-1>BREAK_EVEN)&active[t]&active[t-1]
        if rising[k] and rising.sum()>=5:
            confirmed=(t+1)*5
            break
    return dict(asset=m.ASSETS[k],immediate=(i+1)*5,confirmed=confirmed,
                breadth=int(eligible[row].sum()),drop=float(change[row,k]))


def detect(x):
    m.check(x.shape==(1440,8,8) and np.isfinite(x).all(),"Incomplete day")
    close=x[4::5,:,3]
    active=x[:,:,5].reshape(288,5,8).sum(1)>0
    signal=event(close,active)
    if signal:
        n=signal["immediate"]//5
        prefix=event(close[:n],active[:n])
        m.check(prefix=={**signal,"confirmed":None},"Future information in first entry")
        for r in range(n+1,n+4):
            step=event(close[:r],active[:r])
            expected=signal["confirmed"]
            if expected and expected>r*5:
                expected=None
            m.check(step=={**signal,"confirmed":expected},"Late information in confirmation")
    return signal


def month(job):
    quote,period=job
    start=period+"-01"
    end=spot_archive.following(period)+"-01"
    first=max(start,"2022-01-01" if quote=="USDT" else "2024-04-01")
    end=min(end,START if quote=="USDT" else END)
    days=dates(first,end)
    hashes={}
    panel=[]
    for asset in m.ASSETS:
        if period=="2026-12":
            parts=[]
            for d in days:
                raw,sha=m.candles(d,asset)
                parts.append(raw)
                hashes[d+"-"+asset]=sha
            data=np.concatenate(parts)
        else:
            if quote=="USDT":
                path=minute_spot.ROOT/f"{asset}USDT-1m-{period}.zip"
                data=minute_spot.read(asset,period)
            else:
                path=usdc28.ROOT/usdc28.name(asset,period)
                data=usdc28.read(asset,period)
            hashes[path.name]=m.digest(path)
        panel.append(data[:len(days)*1440])
    x=np.stack(panel,axis=1).reshape(len(days),1440,8,8)
    result=[]
    for day,raw in zip(days,x,strict=True):
        block="prints" if day>=START else "old_"+quote.lower()
        excluded=m.stamp(day) in minute_spot.EXCLUDED
        if excluded:
            m.check(np.isnan(raw).all(),"Incorrect quarantine")
        signal=None if excluded else detect(raw)
        if signal:
            path=CACHE/f"{quote}-{day}.npz"
            sha=train95.save(path,day=day,asset=signal["asset"],quote=quote,
                             data=raw[:,m.ASSETS.index(signal["asset"])])
            signal["data"]=sha
        result.append((block,day,excluded,signal))
    return result,hashes


def run():
    m.check(m.ASSETS==spot_archive.ASSETS and a.DAYS==dates(START,END),"Archive mismatch")
    ready=a.verified()
    files=version()
    inventory=o.inventory()
    ROOT.mkdir(exist_ok=True,parents=True)
    CACHE.mkdir(exist_ok=True,parents=True)
    jobs=[(q,p) for q,first,last in (("USDT","2022-01","2025-07"),("USDC","2024-04","2027-01"))
          for p in spot_archive.months(first,last)]
    blocks={key:{} for key in BLOCKS}
    sources={}
    with ProcessPoolExecutor(max_workers=3,initializer=m.lower_priority) as pool:
        for items,hashes in pool.map(month,jobs):
            sources.update(hashes)
            for key,day,excluded,signal in items:
                if key=="prints":
                    for asset in m.ASSETS:
                        file=day+"-"+asset if day[:7]=="2026-12" else usdc28.name(asset,day[:7])
                        m.check(hashes[file]==inventory[day,asset][1],"Changed candles")
                m.check(day not in blocks[key],"Duplicate date")
                blocks[key][day]=dict(excluded=excluded,signal=signal)
    for key,rows in blocks.items():
        m.check(tuple(rows)==dates(*BLOCKS[key][1:]),"Incomplete dates")
        print(key,len(rows),sum(r["excluded"] for r in rows.values()),sum(bool(r["signal"]) for r in rows.values()),
              sum(bool(r["signal"] and r["signal"]["confirmed"]) for r in rows.values()))
    m.check(version()==files and ready==a.verified(),"Source changed")
    meta=dict(inputs=files,ready=ready,archives=sources,blocks=blocks)
    m.atomic(ROOT/"signals.json",json.dumps(meta,indent=2,allow_nan=False))


def load():
    meta=a.ready94.load(ROOT/"signals.json")
    m.check(meta["inputs"]==version() and meta["ready"]==a.verified(),"Changed signals")
    for k,data in meta["blocks"].items():
        m.check(tuple(data)==dates(*BLOCKS[k][1:]),"Bad dates")
    return meta["blocks"]


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"shocks103.lock") as locked:
        if locked:
            run()
