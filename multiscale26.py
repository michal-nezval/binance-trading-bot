"""Time horizon selection and fixed multi-input temporal convolution experiments."""
import os
if __name__=="__main__":
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[key]="1"

import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter
import numpy as np

from book_models26 import PILOT_PATH, digest, paired_days
from cnn26 import (prepare, fit, forward, normalize, windows, SEEDS, EPOCHS,
                   evaluate, lower_priority, stamp, OUT)
from horizon_inputs26 import BOOKS,CANDLES,SCALES
from report import save_csv,atomic

FUSIONS = {"books":BOOKS,"prices":tuple(CANDLES),"joint":SCALES}
VARIANTS = (*SCALES,*FUSIONS)


def load(path,keys):
    p = path.with_suffix(".multi.npz")
    with np.load(p,allow_pickle=False) as archive:
        meta = json.loads(archive["meta"].item())
        if (meta["ledger"]!=digest(path) or meta["code"]!=digest(Path(__file__).with_name("horizon_inputs26.py"))
                or meta["book_index"]!=digest(path.with_suffix(".horizons.json"))):
            raise ValueError("Stale data, rebuild horizon_inputs26.py")
        lookup = {tuple(key):i for i,key in enumerate(archive["keys"])}
        ids = [lookup[k] for k in keys]
        result = {k:archive[k][ids] for k in SCALES}
    return result,meta


def pool(z, bins=30):
    # Each scale retains its own clock. Each channel advances from oldest to newest.
    # Last channel explicitly records coverage, with zeros for unavailable observations.
    blocks = []
    for part in np.array_split(z,bins,axis=1):
        count = part[:,:,-1:].sum(axis=1)
        avg = part[:,:,:-1].sum(axis=1)/np.maximum(1,count)
        blocks.append(np.hstack((avg,count/part.shape[1])))
    return np.stack(blocks,axis=1)


def standardize(data,indices):
    raw, pooled, weights = {},{},{}
    for name in SCALES:
        values = data[name].astype(float)
        past = values[indices]
        center = np.nanmean(past,axis=(0,1))
        scale = np.maximum(1e-6,np.nanstd(past,axis=(0,1)))
        if not np.isfinite(center).all():
            raise ValueError("Missing training data for "+name)
        weights[name+"_center"] = center
        weights[name+"_scale"] = scale
        z = normalize(values,center,scale)
        pooled[name] = pool(z)
        # Two equal temporal halves require an even input length. Pad at the old end.
        raw[name] = np.pad(z,((0,0),(1,0),(0,0))) if z.shape[1]%2 else z
    for key,scales in FUSIONS.items():
        raw[key] = np.concatenate([pooled[s] for s in scales],axis=2)
    return raw, weights


def ensemble(z,y,train,test,name,weights):
    a,b = windows(z[train]),windows(z[test])
    center,scale = y[train].mean(), max(y[train].std(),1e-6)
    weights.update(avg=center,sd=scale)
    predictions = []
    for seed in SEEDS:
        params = fit(a,(y[train]-center)/scale,seed)
        for i,param in enumerate(params):
            weights[f"{name}_{seed}_{i}"] = param
        predictions.append(center+scale*forward(b,params)[0])
    return np.mean(predictions,axis=0)


def selection(dev):
    return min(SCALES,key=lambda k:dev[k]),min(VARIANTS,key=lambda k:dev[k])


def run(path,validation,check):
    lower_priority()
    if not stamp(validation)<stamp(check):
        raise ValueError("Validation must precede check")
    args,_,_,rows,meta = prepare(path,stamp(check))
    short,y,future,past_keys,future_keys = args
    keys = past_keys+future_keys
    data,source = load(path,keys)
    original = np.concatenate((short,future))
    np.testing.assert_allclose(data["30s"],original,rtol=1e-6,atol=1e-5,equal_nan=True)
    data["30s"] = original
    train = np.flatnonzero([t<stamp(validation) for t,_ in past_keys])
    val = np.flatnonzero([t>=stamp(validation) for t,_ in past_keys])
    if not len(val) or not len(train):
        raise ValueError("Incomplete development split")
    # All replay labels close on their entry day (verified by dataset audit).
    meta.update(dev=validation,check_start=check,dev_train=len(train),val=len(val),
                source=source,archive=digest(path.with_suffix(".multi.npz")),seeds=SEEDS,
                epochs=EPOCHS,fusions=FUSIONS,numpy=np.__version__,
                code={f:digest(Path(__file__).with_name(f)) for f in
                     ("multiscale26.py","cnn26.py","sequence26.py","horizon_books26.py",
                      "book_models26.py","horizon_inputs26.py","review_book26.py")})
    raw = json.dumps(meta,sort_keys=True,indent=2)
    dest = OUT/"horizons"/sha256(raw.encode()).hexdigest()[:16]
    dest.mkdir(parents=True,exist_ok=True)
    print(dest,len(train),len(val),len(y),len(rows),flush=True)
    validation_errors = {}
    coverage = []
    for key,values in data.items():
        n = np.isfinite(values[:,:,0]).sum(axis=1)
        coverage.append([key,len(n),values.shape[1],int(n.min()),float(np.median(n)),
                         int((n>=.9*values.shape[1]).sum())])
    save_csv(dest/"coverage.csv","scale sequences bins minimum median at_least_90pct",coverage)
    frames,weights = standardize(data,train)
    for name in VARIANTS:
        t = perf_counter()
        pred = ensemble(frames[name],y,train,val,name,weights)
        validation_errors[name] = float(np.sqrt(np.mean((pred-y[val])**2)))
        print("dev",name,round(validation_errors[name],3),round(perf_counter()-t,2),flush=True)
    chosen,best = selection(validation_errors)
    atomic(dest/"selection.json",json.dumps(dict(single=chosen,all=best,errors=validation_errors),indent=2))
    print("Selected",chosen,best,flush=True)
    del frames,weights
    train,test = np.arange(len(y)),np.arange(len(y),len(keys))
    frames,weights = standardize(data,train)
    scores = {"mean":np.full(len(test),y.mean())}
    for name in VARIANTS:
        t = perf_counter()
        scores[name] = ensemble(frames[name],y,train,test,name,weights)
        print("check",name,round(perf_counter()-t,2),flush=True)
    np.savez_compressed(dest/"weights.npz",**weights)
    # Reuse the original account limits, treatment of gaps and day-block resampling.
    scores["cnn"] = scores.pop("30s")
    summary,accounts,ledger = evaluate(rows,scores,meta["missing_days"])
    for table,column in ((summary,0),(accounts,2),(ledger,1)):
        for r in table:
            if r[column]=="cnn":
                r[column]="30s"
    scores["30s"]=scores.pop("cnn")
    save_csv(dest/"errors.csv","scale n rmse_bps mae_bps positive wins baseline30_minus_model low95 high95",summary)
    save_csv(dest/"accounts.csv","sample days scale status trades wins net_usdt without_best_day_usdt closed_dd_pct",accounts)
    save_csv(dest/"ledger.csv","sample scale signal asset exit predicted_bps cost net cash",ledger)
    save_csv(dest/"forecasts.csv","signal asset status "+" ".join(scores),
             ([r["signal"],r["asset"],r["status"],*(p[i] for p in scores.values())] for i,r in enumerate(rows)))
    atomic(dest/"manifest.json",raw)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--path",type=Path,default=PILOT_PATH)
    parser.add_argument("--validation",default="2026-11-15")
    parser.add_argument("--check",default="2026-11-22")
    args = parser.parse_args()
    run(args.path,args.validation,args.check)
