"""Causal breakout signals on the full verified minute grid, then paired reference checks."""
import csv
import json
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

import model95 as a
import train95
from model95 import m,o


ROOT=m.BASE/"reports/breakout100"
SPEC=json.loads((m.BASE/"plan100.json").read_text())
DAYS=m.DAYS[2:]
W=len(m.ASSETS)
STEP=o.f.STEP
HORIZON=SPEC["hold"]//STEP
K=o.N-HORIZON+1
ARMS=("volume","plain")


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan100.json","breakout100.py","model95.py",
            "train95.py","panel93.py",*o.CODE)}


def bars():
    manifest=a.panel.verified()
    result=np.empty((len(m.DAYS)*288,W,3))
    for month in sorted({day[:7] for day in m.DAYS}):
        days=[d for d in m.DAYS if d[:7]==month]
        start=m.DAYS.index(days[0])*288
        for k,asset in enumerate(m.ASSETS):
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==manifest[path.name],"Changed minute panel")
            with np.load(path,allow_pickle=False) as z:
                m.check(tuple(z["columns"])==m.COLUMNS and z["days"].tolist()==days
                        and z["asset"].item()==asset,"Incorrect dates or fields")
                x=z["values"].reshape(-1,STEP,len(m.COLUMNS))
                part=result[start:start+len(x),k]
                part[:,0]=x[:,:,m.COLUMNS.index("high")].max(1)
                part[:,1]=x[:,-1,m.COLUMNS.index("close")]
                part[:,2]=x[:,:,m.COLUMNS.index("quote")].sum(1)
    m.check(np.isfinite(result).all() and (result[:,:,1]>0).all() and
            (result[:,:,0]>=result[:,:,1]).all() and (result[:,:,2]>=0).all(),"Bad bars")
    return result


def ratios(ohlcv):
    """Each index represents the end of one completed five-minute bar."""
    m.check(ohlcv.ndim==2 and ohlcv.shape[1]==3 and len(ohlcv)>300,"Missing warmup")
    high,close,turnover=ohlcv.T
    prior=sliding_window_view(high[:-1],288).max(1)
    mean=sliding_window_view(turnover[:-1],288).mean(1)
    active=(close[288:]>prior)&(turnover[288:]>=12500)&(mean>0)
    repeated=sliding_window_view(active[:-1],12).any(1)
    clear=active[12:]&~repeated
    output=np.zeros(len(close))
    np.divide(turnover[300:],mean[12:],out=output[300:],where=clear)
    return output


def grid(values):
    m.check(values.shape==(len(m.DAYS)*288,W,3) and DAYS[0]=="2025-06-30" and
            DAYS[-1]=="2026-12-19" and (K-1)*STEP==1170 and HORIZON==48,"Calendar mismatch")
    # Midnight uses the last completed bar of the preceding UTC day.
    slots=(np.arange(2,len(m.DAYS))[:,None]*288+np.arange(K)[None,:]-1)
    plain=np.zeros((len(DAYS),o.N,W))
    for k in range(W):
        v=values[:,k]
        score=ratios(v)
        plain[:,:K,k]=score[slots]
        points=slots[np.arange(len(DAYS)),(np.arange(len(DAYS))*73+k)%K]
        for j in np.union1d(points,np.flatnonzero(score>0)):
            m.check(score[j]==ratios(v[j-300:j+1])[-1],"Future-dependent event")
    return {"plain":plain,"volume":np.where(plain>=SPEC["multiple"],plain,0.)}


def run():
    ready=a.verified()
    source=version()
    ROOT.mkdir(exist_ok=True,parents=True)
    scores=grid(bars())
    digest=train95.save(ROOT/"scores.npz",days=DAYS,minutes=o.f.DECISIONS,assets=m.ASSETS,**scores)
    m.check(ready==a.verified() and version()==source,"Inputs changed")
    meta=dict(ready=ready,inputs=source,scores=digest)
    m.atomic(ROOT/"signals.json",json.dumps(meta,indent=2))
    for name,x in scores.items():
        print(name,int((x>0).sum()),int((x.max(2)>0).sum()),int((x.max((1,2))>0).sum()),flush=True)


def load():
    info=a.ready94.load(ROOT/"signals.json")
    path=ROOT/"scores.npz"
    m.check(info["ready"]==a.verified() and info["inputs"]==version()
            and info["scores"]==m.digest(path),"Changed breakout rules")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==DAYS and tuple(z["assets"])==m.ASSETS
                and np.array_equal(z["minutes"],o.f.DECISIONS),"Bad event dates")
        return {k:z[k] for k in ARMS}


def matched():
    """Separate, independent tickets. No pack, outcome or later stamp enters the signals."""
    scores=load()
    a.ready94.labels()
    with (o.OUT/"ledger.csv").open(newline="") as stream:
        ledger={(r["day"],r["asset"]):r for r in csv.DictReader(stream)}
    normal=o.SCENARIOS.index("normal")
    rows=[]
    for j,day in enumerate(DAYS):
        selection=scores["plain"][j]
        t=np.flatnonzero(selection.max(1)>0)
        if not len(t):
            continue
        target=selection[t].argmax(1)
        chosen=selection[t,target]
        idx=o.position(t,t+HORIZON)
        values=np.empty((len(t),W))
        flags=np.empty((len(t),W),int)
        for k,asset in enumerate(m.ASSETS):
            data=o.read(day,asset,ledger[day,asset])
            finish=data["finish"][normal,idx]
            flags[:,k]=finish
            net=data["net"][normal,idx]
            m.check(np.array_equal(np.isnan(net),finish==o.MISSING),"Missing outcome")
            values[:,k]=np.where(finish==o.MISSING,0.,net)
        for i,k in enumerate(target):
            other=np.arange(W)!=k
            rows.append([day,int(t[i])*STEP,m.ASSETS[k],chosen[i],values[i,k],values[i,other].mean(),
                         flags[i,k],int((flags[i,other]==o.MISSING).sum()),int((flags[i,other]==o.RESIDUAL).sum())])
    path=ROOT/"matched.csv"
    m.save_csv(path,"day minute asset multiple selected peer_mean finish peer_misses peer_residuals",rows)
    out={}
    for arm in ARMS:
        subset=[r for r in rows if arm=="plain" or r[3]>=SPEC["multiple"]]
        m.check(len(subset)==int((scores[arm].max(2)>0).sum()),"Lost proposals")
        if not subset:
            out[arm]=dict(slots=0,days=0)
            continue
        net,baseline=np.array([[r[4],r[5]] for r in subset]).T
        out[arm]=dict(slots=len(net),days=len({r[0] for r in subset}),net=float(net.mean()),
                 peer_mean=float(baseline.mean()),lift=float((net-baseline).mean()),wins=int((net>0).sum()),
                 missing=sum(int(r[6]==o.MISSING) for r in subset),residual=sum(int(r[6]==o.RESIDUAL) for r in subset),
                 peer_residual=sum(r[8] for r in subset),peer_missing=sum(r[7] for r in subset))
        print(arm,out[arm],flush=True)
    m.atomic(ROOT/"matched.json",json.dumps(dict(scores=m.digest(ROOT/"scores.npz"),digest=m.digest(path),
              arms=out),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"breakout100.lock") as locked:
        if locked:
            run()
            matched()
