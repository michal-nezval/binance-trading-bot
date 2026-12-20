"""Small temporal convolutional regressor, trained only on completed paper examples."""
import os

if __name__=="__main__":
    os.environ["OPENBLAS_NUM_THREADS"]="1"
    os.environ["MKL_NUM_THREADS"]="1"
    os.environ["OMP_NUM_THREADS"]="1"

import argparse
from hashlib import sha256
import json
from pathlib import Path
import numpy as np

from book_models26 import PILOT_PATH, account, dataset, digest, paired_days
from models26 import lower_priority, ridge, tree
from report import atomic, save_csv
from sequence26 import ASSETS, CHANNELS, OUT, STEPS, stamp

WIDTH, FILTERS, EPOCHS = 5, 6, 48
RATE, DECAY = .006, .01
SEEDS = (1701,1702,1703,1704,1705)


def normalize(x, center, scale):
    observed = np.isfinite(x).all(axis=2,keepdims=True)
    z = np.where(observed,np.clip((x-center)/scale,-5,5),0.)
    return np.concatenate((z,observed.astype(float)),axis=2)


def windows(z):
    view = np.lib.stride_tricks.sliding_window_view(z,WIDTH,axis=1)
    return np.ascontiguousarray(view.transpose(0,1,3,2).reshape(len(z),view.shape[1],-1))


def init(channels,seed):
    rng = np.random.default_rng(seed)
    return [rng.normal(0,channels**-.5,(channels,FILTERS)),np.zeros(FILTERS),
            rng.normal(0,.1,2*FILTERS),np.zeros(1)]


def forward(x,params):
    w,b,v,c = params
    hidden = np.tanh(x.reshape(-1,x.shape[-1])@w+b).reshape(len(x),2,-1,FILTERS)
    pooled = hidden.mean(axis=2).reshape(len(x),-1)
    return pooled@v+c,hidden,pooled


def gradient(x,y,params):
    pred,h,pool = forward(x,params)
    residual = (pred-y)/len(y)
    dpool = (residual[:,None]*params[2]).reshape(len(x),2,1,FILTERS)
    dz = (dpool*(1-h*h)/h.shape[2]).reshape(-1,FILTERS)
    return [x.reshape(-1,x.shape[-1]).T@dz+DECAY*params[0],dz.sum(0),
            pool.T@residual+DECAY*params[2],np.array([residual.sum()])]


def fit(x,y,seed,epochs=EPOCHS):
    if not len(x) or len(x)!=len(y) or not np.isfinite(y).all():
        raise ValueError("Invalid training rows")
    params = init(x.shape[-1],seed)
    first,second = [[np.zeros_like(p) for p in params] for _ in range(2)]
    for step in range(1,epochs+1):
        grad = gradient(x,y,params)
        for i,g in enumerate(grad):
            first[i] = .9*first[i]+.1*g
            second[i] = .999*second[i]+.001*g*g
            params[i] -= RATE*(first[i]/(1-.9**step))/(np.sqrt(second[i]/(1-.999**step))+1e-8)
    return params


def shuffle(x,keys):
    """Keep the same snapshots and latest snapshot, break the order of the preceding 29."""
    result = x.copy()
    for i,(signal,asset) in enumerate(keys):
        rng = np.random.default_rng([26,int(signal),int(asset)])
        result[i,:-1] = x[i,rng.permutation(len(x[i])-1)]
    return result


def train(train_x,y,future,train_keys,future_keys):
    center = np.nanmean(train_x,axis=(0,1))
    scale = np.maximum(1e-6,np.nanstd(train_x,axis=(0,1)))
    avg,sd = y.mean(),max(y.std(),1e-6)
    weights = dict(center=center,scale=scale,avg=avg,sd=sd)
    a,b = normalize(train_x,center,scale),normalize(future,center,scale)
    preds = {}
    for mode in ("cnn","shuffled"):
        x = windows(a if mode=="cnn" else shuffle(a,train_keys))
        test = windows(b if mode=="cnn" else shuffle(b,future_keys))
        ensemble = []
        for seed in SEEDS:
            params = fit(x,(y-avg)/sd,seed)
            for i,param in enumerate(params):
                weights[f"{mode}_{seed}_{i}"] = param
            values = avg+sd*forward(test,params)[0]
            ensemble.append(values)
        preds[mode] = np.mean(ensemble,axis=0)
    return preds, weights


def predict(weights,frames,mode="cnn",keys=None):
    z = normalize(frames,weights["center"],weights["scale"])
    if mode=="shuffled":
        z = shuffle(z,keys)
    x = windows(z)
    result = []
    for seed in SEEDS:
        params = [weights[f"{mode}_{seed}_{i}"] for i in range(4)]
        result.append(weights["avg"]+weights["sd"]*forward(x,params)[0])
    return np.mean(result,axis=0)


def prepare(path,cutoff):
    seqfile = path.with_suffix(".sequences.npz")
    with np.load(seqfile,allow_pickle=False) as data:
        if (data["ledger"].item()!=digest(path) or tuple(data["channels"])!=CHANNELS or
                data["source"].item()!=digest(Path(__file__).with_name("sequence26.py"))):
            raise ValueError("Regenerate sequences for this ledger")
        frames = {tuple(k):v for k,v in zip(data["keys"],data["values"],strict=True)}
        if len(frames)!=len(data["keys"]):
            raise ValueError("Duplicate signal")
    valid,x,y,incomplete,meta = dataset(path)
    def key(r):
        return int(r["signal"]), ASSETS.index(r["asset"])
    past = [i for i,r in enumerate(valid) if int(r["exit"])<cutoff]
    candidates = [(r,v) for r,v in list(zip(valid,x))+incomplete if int(r["signal"])>=cutoff]
    candidates.sort(key=lambda t:key(t[0]))
    if not past or not candidates:
        raise ValueError("Both chronological periods must have data")
    rows,future_x = zip(*candidates)
    train_keys = [key(valid[i]) for i in past]
    future_keys = [key(r) for r in rows]
    def extract(keys):
        a = np.stack([frames[k] for k in keys])
        present = np.isfinite(a).all(axis=2)
        if (a.shape!=(len(keys),STEPS,len(CHANNELS)) or not present[:,-1].all()
                or np.any(present.sum(axis=1)<18) or np.any(present!=np.isfinite(a).any(axis=2))):
            raise ValueError("Insufficient or incomplete sequences")
        return a
    a,b = extract(train_keys),extract(future_keys)
    meta.update(ledger=digest(path),sequences=digest(seqfile),train=len(a),check=len(b),
                missing_steps=int(np.isnan(a[:,:,0]).sum()+np.isnan(b[:,:,0]).sum()))
    return (a,y[past],b,train_keys,future_keys),x[past],np.array(future_x),rows,meta


def evaluate(rows,scores,missing):
    days = np.array([r["day"] for r in rows])
    done = np.array([r["status"]=="done" for r in rows])
    actual = np.array([10000*float(r["net"])/float(r["cost"]) for r in rows if r["status"]=="done"])
    if not len(actual):
        raise ValueError("No complete check outcomes")
    summary,accounts,ledger = [],[],[]
    ref = scores["cnn"][done]
    def error(p):
        return np.sqrt(np.mean((p-actual)**2))
    for name,p in scores.items():
        if not np.isfinite(p).all():
            raise ValueError("Invalid forecast")
        val = p[done]
        lo,hi = paired_days(actual,val,ref,days[done])
        summary.append([name,len(actual),error(val),np.mean(abs(val-actual)),int(sum(val>0)),
                        int(sum((val>0)&(actual>0))),error(ref)-error(val),lo,hi])
        for label,mask in (("all",np.ones(len(rows),dtype=bool)),("complete_days",~np.isin(days,missing))):
            if mask.any():
                stats, trades = account([r for r,use in zip(rows,mask) if use],p[mask])
                accounts.append([label,len(set(days[mask])),name,*stats])
                ledger.extend([[label,name,*t] for t in trades])
    return summary,accounts,ledger


def run(path,check):
    lower_priority()
    import catboost, lightgbm
    args,base,future,rows,meta = prepare(path,stamp(check))
    print("train",meta["train"],"check",meta["check"],"missing seconds",meta["missing_steps"],flush=True)
    scores,weights = train(*args)
    y = args[1]
    scores["mean"] = np.full(len(rows),y.mean())
    scores["ridge"] = ridge(base,y,future)
    for name in ("catboost","lightgbm"):
        scores[name] = tree(name,base,y,future)
    summary,accounts,ledger = evaluate(rows,scores,meta["missing_days"])
    meta.update(check_start=check,channels=CHANNELS,seeds=SEEDS,epochs=EPOCHS,width=WIDTH,
                filters=FILTERS,step=RATE,decay=DECAY,steps=STEPS,
                versions=[np.__version__,catboost.__version__,lightgbm.__version__],
                code={f:digest(Path(__file__).with_name(f)) for f in
                      ("cnn26.py","sequence26.py","book_models26.py","models26.py","contest26.py")})
    raw = json.dumps(meta,sort_keys=True,indent=2)
    dest = OUT/"cnn"/sha256(raw.encode()).hexdigest()[:16]
    dest.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(dest/"weights.npz",**weights)
    with np.load(dest/"weights.npz",allow_pickle=False) as saved:
        for name in ("cnn","shuffled"):
            np.testing.assert_allclose(scores[name],predict(saved,args[2],name,args[4]),atol=1e-8)
    save_csv(dest/"errors.csv","model n rmse_bps mae_bps positive wins cnn_minus_model low95 high95",summary)
    save_csv(dest/"accounts.csv","sample days model status trades wins net_usdt without_best_day_usdt closed_dd_pct",accounts)
    save_csv(dest/"ledger.csv","sample model signal asset exit predicted_bps cost net cash",ledger)
    save_csv(dest/"predictions.csv","signal asset status "+" ".join(scores),
             ([r["signal"],r["asset"],r["status"],*(p[i] for p in scores.values())] for i,r in enumerate(rows)))
    atomic(dest/"manifest.json",raw)
    print(dest,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--path",type=Path,default=PILOT_PATH)
    parser.add_argument("--check",default="2026-11-22")
    args = parser.parse_args()
    run(args.path,args.check)
