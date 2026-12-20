"""Expanding-window learning curves and a locked December paper comparison."""
import os
if __name__ in ("__main__","__mp_main__"):
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
        os.environ[key]="1"

from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from cnn26 import (ASSETS,SEEDS,OUT,RATE,gradient,forward,init,normalize,windows,
                   stamp,prepare,evaluate,digest,lower_priority)
from horizon_books26 import CACHE
from horizon_inputs26 import bars,combine
from minute_spot import read,MINUTE
from partial26 import FOLDER,MONTH,DATES
import pretrain26 as pre
from report import atomic,save_csv

PATH = OUT/"v2-2026-11-01-2026-12-20-ADA-LINK-DOGE.csv"
DATES_DEV = ("2026-11-15","2026-11-22","2026-12-01","2026-12-10")
STEPS = (12,24,48,96,192,384)
MODELS = {"hour":SEEDS,"short":SEEDS,"candles":pre.SEEDS,"transfer":pre.SEEDS}


def hourly(path,keys):
    source = json.loads(path.with_suffix(".horizons.json").read_text())
    if source["ledger"]!=digest(path) or source["code"]!=digest(Path("horizon_books26.py")):
        raise ValueError("Rebuild hourly cache")
    values = {}
    for day,asset,token,checksum in source["files"]:
        file = CACHE/(token+".npz")
        if digest(file)!=checksum:
            raise ValueError("Changed book cache")
        with np.load(file,allow_pickle=False) as a:
            for signal,v in zip(a["signals"],combine(a["slow"],15),strict=True):
                key = (int(signal),ASSETS.index(asset))
                if key in values:
                    raise ValueError("Duplicate signal")
                values[key] = v
    return np.stack([values[k] for k in keys])


def candles(keys):
    start = stamp("2026-10-31")
    signals,assets = np.array(keys).T
    out = np.empty((len(keys),pre.LENGTH,6),np.float32)
    with np.load(FOLDER/(MONTH+".npz"),allow_pickle=False) as data:
        if tuple(data["assets"])!=ASSETS or tuple(data["dates"])!=DATES:
            raise ValueError("Wrong December panel")
        values = data["values"]
    for idx in sorted(set(assets)|{0}):
        symbol = ASSETS[idx]
        raw = np.vstack([read(symbol,"2026-10")[-1440:],read(symbol,"2026-11"),
                         values[idx].reshape(-1,8)])
        series = bars(raw,pre.WIDTH)
        if idx==0:
            btc = series
        mask = assets==idx
        if mask.any():
            out[mask] = pre.clips(series,btc,(signals[mask]-start)//MINUTE)
    if not np.isfinite(out).all():
        raise ValueError("Missing candles")
    return out


def checkpoints(x,y,params,steps):
    first,second = [[np.zeros_like(p) for p in params] for _ in range(2)]
    if 0 in steps:
        yield 0,params
    for step in range(1,max(steps)+1):
        for i,g in enumerate(gradient(x,y,params)):
            first[i] = .9*first[i]+.1*g
            second[i] = .999*second[i]+.001*g*g
            params[i] -= RATE*(first[i]/(1-.9**step))/(np.sqrt(second[i]/(1-.999**step))+1e-8)
        if step in steps:
            yield step,params


def learn(name,seed,train,y,test,steps,save):
    train,test = train.astype(float),test.astype(float)
    if name=="transfer":
        with np.load(pre.PRE/"weights.npz",allow_pickle=False) as w:
            center,scale,avg,sd = [w[k] for k in ("center","scale","avg","sd")]
            params = [w[f"{int(w['best'])}_{seed}_{j}"].astype(float) for j in range(4)]
    else:
        center = np.nanmean(train,axis=(0,1))
        scale = np.maximum(1e-6,np.nanstd(train,axis=(0,1)))
        avg,sd = y.mean(),max(1e-6,y.std())
        params = None
    x = windows(normalize(train,center,scale))
    future = windows(normalize(test,center,scale))
    if params is None:
        params = init(x.shape[-1],seed)
    weights = dict(center=center,scale=scale,avg=avg,sd=sd)
    results = {}
    for n,p in checkpoints(x,(y-avg)/sd,params,steps):
        results[n] = avg+sd*forward(future,p)[0]
        if save:
            for j,v in enumerate(p):
                weights[f"{n}_{seed}_{j}"] = v.copy()
    return results,weights


def batch(pool,data,y,train,test,plan,save=False):
    pending = {}
    for name,steps in plan.items():
        a = data[name]
        pending[name] = [pool.submit(learn,name,s,a[train],y[train],a[test],steps,save)
                         for s in MODELS[name]]
    scores = {"mean":np.full(len(test),y[train].mean())}
    weights = {}
    for name,jobs in pending.items():
        fits = [job.result() for job in jobs]
        for n in plan[name]:
            scores[f"{name}_{n}"] = np.mean([p[n] for p,_ in fits],axis=0)
        if save:
            for _,w in fits:
                weights.update({name+"_"+k:v for k,v in w.items()})
    if not all(np.isfinite(p).all() for p in scores.values()):
        raise ValueError("Invalid prediction")
    return scores,weights


def folds(keys):
    t = np.array([k[0] for k in keys])
    if t.max()>=stamp(DATES_DEV[-1]):
        raise ValueError("Test leakage")
    for start,end in zip(DATES_DEV,DATES_DEV[1:]):
        train = np.flatnonzero(t<stamp(start))
        test = np.flatnonzero((t>=stamp(start))&(t<stamp(end)))
        if not len(train) or not len(test):
            raise ValueError("Empty fold")
        yield start,train,test


def select(pool,data,keys,y,dest):
    plan = {name:((0,)+STEPS if name=="transfer" else STEPS) for name in MODELS}
    errors,history = {},[]
    for start,train,val in folds(keys):
        scores,_ = batch(pool,data,y,train,val,plan)
        for name,p in scores.items():
            err = float(np.sqrt(np.mean((p-y[val])**2)))
            errors.setdefault(name,[]).append(err)
            history.append([start,len(train),len(val),name,err,int(sum(p>0))])
        print(start,len(train),len(val),errors["short_48"][-1],flush=True)
    means = {k:float(np.mean(v)) for k,v in errors.items()}
    best = {k:min(plan[k],key=lambda n:means[f"{k}_{n}"]) for k in MODELS}
    chosen = min(means,key=means.get)
    save_csv(dest/"validation.csv","start train validation model rmse_bps positive",history)
    atomic(dest/"selection.json",json.dumps(dict(chosen=chosen,best=best,mean_rmse=means),indent=2))
    return best


def restore(weights,data,name,n):
    center,scale,avg,sd = [weights[name+"_"+k] for k in ("center","scale","avg","sd")]
    test = windows(normalize(data.astype(float),center,scale))
    return np.mean([avg+sd*forward(test,[weights[f"{name}_{n}_{seed}_{j}"] for j in range(4)])[0]
                    for seed in MODELS[name]],axis=0)


def run():
    lower_priority()
    args,_,_,rows,meta = prepare(PATH,stamp(DATES_DEV[-1]))
    x,y,future,past,later = args
    keys = past+later
    manifest = json.loads((pre.PRE/"manifest.json").read_text())
    if manifest["source"]!=digest(Path("pretrain26.py")) or stamp(manifest["stop"]+"-01")>min(past)[0]:
        raise ValueError("Check pretraining boundary")
    data = dict(short=np.concatenate([x,future]),hour=hourly(PATH,keys),candles=candles(keys))
    data["transfer"] = data["candles"]
    files = [Path(f+".py") for f in ("long26","cnn26","horizon_inputs26","pretrain26",
             "partial26","book_models26","horizon_books26","sequence26","review_book26")]
    files.extend([PATH.with_suffix(".horizons.json"),pre.PRE/"manifest.json",pre.PRE/"weights.npz",
                  FOLDER/(MONTH+".npz")])
    meta.update(dev=DATES_DEV,steps=STEPS,seeds=MODELS,numpy=np.__version__,
                files={str(f):digest(f) for f in files},
                inputs_sha={k:sha256(v.tobytes()).hexdigest() for k,v in data.items()})
    raw = json.dumps(meta,sort_keys=True,indent=2)
    dest = OUT/"long"/sha256(raw.encode()).hexdigest()[:16]
    dest.mkdir(parents=True,exist_ok=True)
    print(dest,len(y),len(rows),flush=True)
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        best = select(pool,data,past,y,dest)
        print("Locked",best,flush=True)
        plan = {k:sorted({v,48,max(STEPS)}) for k,v in best.items()}
        train = np.arange(len(y))
        test = np.arange(len(y),len(keys))
        scores,weights = batch(pool,data,y,train,test,plan,True)
        old = np.flatnonzero([t<stamp(DATES_DEV[1]) for t,_ in past])
        prev,ow = batch(pool,data,y,old,test,{"short":[48]},True)
        scores["original_577"] = prev["short_48"]
        weights.update({"original_"+k:v for k,v in ow.items()})
        scores["cnn"] = scores.pop("short_48")
    np.savez_compressed(dest/"weights.npz",**weights)
    with np.load(dest/"weights.npz",allow_pickle=False) as w:
        for name,steps in plan.items():
            for n in steps:
                label = "cnn" if (name,n)==("short",48) else f"{name}_{n}"
                np.testing.assert_allclose(scores[label],restore(w,data[name][test],name,n),atol=1e-8)
        old_w = {k.removeprefix("original_"):w[k] for k in w.files if k.startswith("original_")}
        np.testing.assert_allclose(scores["original_577"],restore(old_w,future,"short",48),atol=1e-8)
    summary,accounts,ledger = evaluate(rows,scores,meta["missing_days"])
    save_csv(dest/"errors.csv","model n rmse_bps mae_bps positive wins cnn_minus_model low95 high95",summary)
    save_csv(dest/"accounts.csv","sample days model status trades wins net_usdt without_best_day_usdt closed_dd_pct",accounts)
    save_csv(dest/"ledger.csv","sample model signal asset exit predicted_bps cost net cash",ledger)
    save_csv(dest/"predictions.csv","signal asset status "+" ".join(scores),
             ([r["signal"],r["asset"],r["status"],*(p[i] for p in scores.values())] for i,r in enumerate(rows)))
    atomic(dest/"manifest.json",raw)
    print(dest,"verified",flush=True)


if __name__=="__main__":
    run()
