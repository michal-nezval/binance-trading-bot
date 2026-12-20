"""Fit the plan40 USDC models and transfer monthly predictions without refitting on USDT."""
import json
from pathlib import Path
import numpy as np
from periodic27 import PARAMS
from intraday40 import (ASSETS, CACHE, DAY, END, FIELDS, LAST, OUT, PLAN, VERSION, atomic, digest,
                        features, following, lower_priority, months, stamp, utc)
from report import save_csv

LEFT = stamp(PLAN["start"])
RIGHT = stamp(PLAN["end_exclusive"])


def verify():
    meta = json.loads((CACHE/"manifest.json").read_text())
    if meta["version"]!=VERSION or tuple(meta["assets"])!=ASSETS:
        raise ValueError("Cache configuration mismatch")
    return meta


def load(meta,q,month):
    p = CACHE/f"{q}-{month}.npz"
    if digest(p)!=meta["files"][p.name]["sha"]:
        raise ValueError("Cache mismatch")
    return np.load(p,allow_pickle=False)


def dataset(meta,quote):
    X,Y,T = [],[],[]
    prior = None
    for month in months(PLAN["history"][:7] if quote=="USDC" else "2024-12",END):
        with load(meta,quote,month) as f:
            bars,y = f["bars"],f["y"]
        t = np.arange(stamp(month+"-01"),stamp(following(month)+"-01"),DAY,dtype=np.int64)
        if prior is None:
            X.append(features(bars))
            y,t = y[1:],t[1:]
        else:
            X.append(features(np.concatenate([prior,bars])))
        T.append(t)
        if quote=="USDC":
            Y.append(y)
        prior = bars[-96:]
    t,x = np.concatenate(T),np.concatenate(X)
    if x.shape!=(len(t),LAST,len(ASSETS),len(FIELDS)) or not np.isfinite(x).all() or np.any(np.diff(t)!=DAY):
        raise ValueError("Misaligned features")
    return t,x,np.concatenate(Y) if Y else None


def train_rows(t,cutoff):
    if np.any(np.diff(t)!=DAY) or np.any(t%DAY) or cutoff%DAY:
        raise ValueError("Misaligned daily grid")
    chosen = (t>=cutoff-PLAN["window_days"]*DAY)&(t+DAY<cutoff)
    if chosen.sum()<250:
        raise ValueError("Insufficient historical days")
    return chosen


def main():
    lower_priority()
    import lightgbm as lgb
    meta = verify()
    t,x,y = dataset(meta,"USDC")
    u,z,_ = dataset(meta,"USDT")
    if y.shape!=x.shape[:-1] or not np.isfinite(y).all():
        raise ValueError("Invalid training targets")
    days = np.arange(LEFT,RIGHT,DAY,dtype=np.int64)
    scores = {q:np.full((len(days),LAST,len(ASSETS)),np.nan) for q in ("USDC","USDT")}
    records = []
    for month in months(PLAN["start"][:7],END):
        start,stop = stamp(month+"-01"),stamp(following(month)+"-01")
        fit = train_rows(t,start)
        train = lgb.Dataset(x[fit].reshape(-1,len(FIELDS)),label=y[fit].ravel(),
                            feature_name=list(FIELDS),categorical_feature=["asset"])
        model = lgb.train(PARAMS,train,num_boost_round=100)
        path = OUT/f"model-{month}.txt"
        model.save_model(str(path))
        stored = lgb.Booster(model_file=str(path))
        use = (days>=start)&(days<stop)
        counts = []
        for q,clock,values in (("USDC",t,x),("USDT",u,z)):
            ids = (clock>=start)&(clock<stop)
            np.testing.assert_array_equal(clock[ids],days[use])
            pred = stored.predict(values[ids].reshape(-1,len(FIELDS)),num_threads=2)
            scores[q][use] = pred.reshape(-1,LAST,len(ASSETS))
            counts.append(int((scores[q][use].max(2)>0).sum()))
        records.append([month,utc(t[fit][0])[:10],utc(t[fit][-1])[:10],int(fit.sum()),int(y[fit].size),
                        *counts,digest(path)])
        print(*records[-1][:-1],flush=True)
    if not all(np.isfinite(s).all() for s in scores.values()):
        raise ValueError("Missing out-of-month predictions")
    file = OUT/"scores.npz"
    np.savez_compressed(file,t=days,**scores)
    save_csv(OUT/"models.csv","month first last days examples usdc_positive usdt_positive sha",records)
    atomic(OUT/"training.json",json.dumps(dict(params=PARAMS,trees=100,lightgbm=lgb.__version__,
           sources=VERSION,trainer=digest(Path(__file__)),manifest=digest(CACHE/"manifest.json"),
           scores=digest(file),fields=FIELDS),indent=2))


if __name__=="__main__":
    main()
