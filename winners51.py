"""Expanding walk-forward three-class outcome model, including failures and no-fills."""
from pathlib import Path
import json
import numpy as np
from examples51 import (CACHE,OUT,SPEC,NAMES,ASSETS,DAY,LAST,END,PLAN,digest,stamp,months,save_csv,
                        utc,lower_priority,atomic)
from walk40 import dataset,verify,LEFT,RIGHT,PARAMS
from intraday40 import CACHE as CONTROL, VERSION

CONFIG = dict(PARAMS,objective="multiclass",num_class=3,num_leaves=8,min_data_in_leaf=1500,num_threads=4)
DATES = np.arange(LEFT,RIGHT,DAY,dtype=np.int64)


def sources():
    return {f:digest(Path(f)) for f in ("plan51.json","examples51.py","winners51.py",str(CACHE/"manifest.json"))}


def corpus():
    meta = json.loads((CACHE/"manifest.json").read_text())
    if (meta["builder"]!=digest(Path("examples51.py")) or tuple(meta["fields"])!=NAMES or
        meta["plan"]!=digest(Path("plan51.json")) or meta["dataset"]!=digest(CACHE/"dataset.npz")):
        raise ValueError("Changed examples")
    return np.load(CACHE/"dataset.npz",allow_pickle=False)


def folds():
    starts = list(months(PLAN["start"][:7],END))[::3]+[END]
    for a,b in zip(starts,starts[1:]):
        yield a,stamp(a+"-01"),stamp(b+"-01")


def selection(t,start):
    if np.any(np.diff(t)<=0) or np.any(t%DAY) or start%DAY:
        raise ValueError("Invalid clock")
    chosen = t+DAY<start
    if int(chosen.sum())<1000:
        raise ValueError("Short history")
    return chosen


def values(labels,y):
    return np.array([y[labels==i].mean() for i in range(3)])


def decide(prob,means):
    if (not np.isfinite(prob).all() or prob.shape[-1]!=3 or np.any(prob<0) or
            not np.allclose(prob.sum(-1),1) or not np.isfinite(means).all()):
        raise ValueError("Invalid distribution")
    expected = prob@means
    return np.where((prob[...,2]>prob[...,0])&(expected>0),expected,0.)


def main():
    import lightgbm as lgb
    lower_priority()
    before = sources()
    with corpus() as data:
        t,x,y,labels = (data[k] for k in ("t","x","y","classes"))
    meta = verify()
    primary = x[t>=LEFT]
    np.testing.assert_array_equal(t[t>=LEFT],DATES)
    clock,control,truth = dataset(meta,"USDC")
    np.testing.assert_array_equal(primary[:,:,:,:-1],control[clock>=LEFT])
    np.testing.assert_array_equal(y[t>=LEFT],truth[clock>=LEFT])
    del control,truth
    u,z,_ = dataset(meta,"USDT")
    np.testing.assert_array_equal(u[u>=LEFT],DATES)
    z = z[u>=LEFT]
    transfer = np.concatenate((z,np.zeros((*z.shape[:-1],1),dtype=np.float32)),axis=3)
    shape = (len(DATES),LAST,len(ASSETS))
    out = {q:np.full(shape,np.nan) for q in ("USDC","USDT")}
    probabilities = np.full((*shape,3),np.nan)
    records = []
    for month,start,stop in folds():
        fit = selection(t,start)
        end = int(fit.sum())
        means = values(labels[:end],y[:end])
        n = len(NAMES)
        train = lgb.Dataset(x[:end].reshape(-1,n),label=labels[:end].ravel(),
                            feature_name=list(NAMES),categorical_feature=["asset","usdc"])
        model = lgb.train(CONFIG,train,num_boost_round=80)
        file = OUT/f"model-{month}.txt"
        model.save_model(str(file))
        stored = lgb.Booster(model_file=str(file))
        use = (DATES>=start)&(DATES<stop)
        counts = []
        for q,panel in (("USDC",primary),("USDT",transfer)):
            p = stored.predict(panel[use].reshape(-1,n),num_threads=4).reshape(-1,LAST,len(ASSETS),3)
            if q=="USDC":
                probabilities[use] = p
            out[q][use] = decide(p,means)
            counts.append(int((out[q][use].max(2)>0).sum()))
        records.append([month,utc(t[end-1])[:10],end,labels[:end].size,int((labels[:end]==2).sum()),
                        *means,*counts,digest(file)])
        print(*records[-1][:-1],flush=True)
        del train,model,stored
    if sources()!=before or not all(np.isfinite(v).all() for v in out.values()):
        raise ValueError("Incomplete run")
    path = OUT/"scores.npz"
    np.savez_compressed(path,t=DATES,prob=probabilities,**out)
    save_csv(OUT/"models.csv","first_month last_training_day days examples wins mean_loss mean_other mean_win usdc_signals usdt_signals sha",records)
    atomic(OUT/"training.json",json.dumps(dict(spec=SPEC,params=CONFIG,rounds=80,lightgbm=lgb.__version__,
           sources=VERSION,trainer=before,scores=digest(path),fields=NAMES,manifest=digest(CONTROL/"manifest.json")),indent=2))


if __name__=="__main__":
    main()
