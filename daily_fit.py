"""Refit only from fully settled prior days, using all potential decisions for training."""
import json
from pathlib import Path

import numpy as np

from daily_policy import SYMBOLS,SLOTS,Model,describe,features,MODEL,VERSION,signal
from market import STEP,utc,stamp
from minute_spot import EXCLUDED
from regime_test import FIRST,LAST
from report import atomic,save_csv
from spot_archive import ASSETS,DAY

START=stamp("2021-01-01")
OUT=Path("reports/daily")
INPUT=Path("data/flow_main.npy")


def observation(a,k):
    if k<97:
        return None
    values={}
    for symbol in ("BTC",*SYMBOLS):
        j=ASSETS.index(symbol)
        close=a[3,j,k-97:k]
        v=a[4,j,k-97:k]
        if not np.isfinite(close).all() or not np.isfinite(v).all() or v[-1]<=0 or v[:-1].sum()<=0:
            return None
        values[symbol]=describe(close,float(v[-1]/v[:-1].mean()),float(a[5,j,k-1]/v[-1]))
    return values


def outcome(a,k,symbol):
    # A full 15-minute wait, then 3h30m to the first scheduled exit slice.
    # Training labels are clipped gross returns, not reported portfolio results.
    j=ASSETS.index(symbol)
    start=k+1
    end=start+14
    p=a[0,j,start]
    if not np.isfinite(a[0,j,start:end+1]).all():
        return None
    if np.min(a[2,j,start:end])<=.92*p:
        return -.08
    return float(np.clip(a[0,j,end]/p-1,-.08,.08))


def train(rows,cutoff):
    prior=[(x,y) for t,x,y in rows if cutoff-365*DAY<=t<cutoff]
    if cutoff%DAY or len(prior)<4000:
        raise ValueError("Insufficient prior observations")
    x,y=map(np.asarray,zip(*prior))
    xm,ym=x.mean(0),y.mean()
    z=x-xm
    # Fixed regularization. Fit the intercept separately.
    w=np.linalg.solve(z.T@z+np.eye(x.shape[1])*len(x)*.1,z.T@(y-ym))
    return Model(cutoff,float(ym-xm@w),tuple(map(float,w))),len(prior)


def build():
    a=np.load(INPUT,mmap_mode="r")
    if a.shape!=(6,len(ASSETS),(LAST-START)//STEP):
        raise ValueError("Unexpected 15m archive")
    decisions,rows,fits=[],[],[]
    for day in range(START,LAST,DAY):
        if day>=FIRST and utc(day)[8:10]=="01":
            model,count=train(rows,day)
            fits.append([utc(day),count,model.intercept,*model.weights])
            rows=[r for r in rows if r[0]>=day-365*DAY]
        if day in EXCLUDED:
            continue
        for slot in SLOTS:
            t=day+slot*STEP
            k=(t-START)//STEP
            values=observation(a,k)
            if values is None:
                continue
            if day>=FIRST:
                symbol,score=model.choose(t,values)
                decisions.append([utc(t),utc(model.cutoff),symbol,score,int(signal(t,score))])
            for asset in SYMBOLS:
                y=outcome(a,k,asset)
                if y is not None:
                    rows.append((t,features(values,asset,slot),y))
    final,count=train(rows,LAST)
    fits.append([utc(LAST),count,final.intercept,*final.weights])
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"fits.csv","cutoff_utc samples intercept "+" ".join(f"w{i}" for i in range(len(final.weights))),fits)
    save_csv(OUT/"decisions.csv","decision_utc fitted_before_utc symbol forecast eligible",decisions)
    atomic(MODEL,json.dumps(dict(version=VERSION,**vars(final)),allow_nan=False))
    print(len(fits),"monthly fits,",len(decisions),"decisions,",count,"training examples",flush=True)


if __name__=="__main__":
    build()
