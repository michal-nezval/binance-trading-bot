"""Pairwise training on prior winners and similarly volatile adverse episodes."""
import json
from pathlib import Path
import numpy as np
from examples51 import episodes,OUT as BASE,NAMES,ASSETS
from winners51 import (DATES,LEFT,DAY,CONFIG,CONTROL,VERSION,corpus,digest,atomic,lower_priority,
                       save_csv,selection,folds,dataset,verify)
from review51 import hard_pairs
from verify40 import check

OUT = Path("reports/contrast52")
SPEC = json.loads(Path("plan52.json").read_text())
PARAMS = dict(CONFIG,objective="lambdarank",metric="ndcg",min_data_in_leaf=200,seed=5200,num_threads=2)
PARAMS.pop("num_class")
ATR = NAMES.index("atr14")


def sources():
    return {f:digest(Path(f)) for f in ("plan52.json","contrast52.py","examples51.py","review51.py",
            "winners51.py",str(BASE/"scores.npz"),str(BASE/"training.json"))}


def symmetric(c,x,t):
    labels = c.copy()
    adverse_start = episodes(2-c)
    labels[(c==0)&~adverse_start]=1
    return list(hard_pairs(labels,x[...,ATR],t))


def groups(x,pairs):
    ids = np.asarray(pairs,dtype=np.int64)
    if ids.ndim!=3 or ids.shape[1:]!=(2,3) or np.any(ids[:,0,2]!=ids[:,1,2]):
        raise ValueError("Invalid pair alignment")
    swap = np.random.default_rng(5200).integers(0,2,len(ids)).astype(bool)
    ids[swap] = ids[swap,::-1,:]
    target = np.tile([1,0],(len(ids),1))
    target[swap] = target[swap,::-1]
    rows = x[tuple(ids.reshape(-1,3).T)]
    return rows,target.ravel()


def veto(control,ranks,median):
    if (control.shape!=ranks.shape or median.shape!=(len(ASSETS),) or
            not all(np.isfinite(v).all() for v in (ranks,median,control))):
        raise ValueError("Invalid veto input")
    best = control.argmax(2)
    keep = (np.arange(len(ASSETS))==best[:,:,None])&(ranks>median)&(control>0)
    return np.where(keep,control,0.)


def train(folder,extra_sources,rules,pair_fn,*,augment=None):
    import lightgbm as lgb
    lower_priority()
    before = extra_sources()
    check(digest(BASE/"scores.npz")==rules["control"],"Changed baseline")
    folder.mkdir(exist_ok=True,parents=True)
    with corpus() as data:
        t,x,c = data["t"],data["x"],data["classes"]
    np.testing.assert_array_equal(t[t>=LEFT],DATES)
    u,z,_ = dataset(verify(),"USDT")
    z = z[u>=LEFT]
    np.testing.assert_array_equal(u[u>=LEFT],DATES)
    transfer = np.concatenate((z,np.zeros((*z.shape[:-1],1),dtype=np.float32)),axis=3)
    names = NAMES
    if augment is not None:
        more,extra,other = augment(t,DATES)
        if not np.isfinite(extra).all() or not np.isfinite(other).all():
            raise ValueError("Non-finite extra features")
        x = np.concatenate((x,extra),axis=3)
        transfer = np.concatenate((transfer,other),axis=3)
        names = names+more
    panels = dict(USDC=x[t>=LEFT],USDT=transfer)
    with np.load(BASE/"scores.npz",allow_pickle=False) as data:
        np.testing.assert_array_equal(data["t"],DATES)
        base = {q:data[q] for q in panels}
    out = {q:np.full_like(base[q],np.nan) for q in panels}
    rank = np.full_like(base["USDC"],np.nan)
    models = []
    for m,start,stop in folds():
        end = int(selection(t,start).sum())
        pairs = pair_fn(c[:end],x[:end],t[:end])
        rows,target = groups(x,pairs)
        train = lgb.Dataset(rows,label=target,group=np.full(len(pairs),2,dtype=np.int32),
                            feature_name=list(names),categorical_feature=["asset","usdc"])
        model = lgb.train(PARAMS,train,num_boost_round=60)
        path = folder/f"model-{m}.txt"
        model.save_model(str(path))
        stored = lgb.Booster(model_file=str(path))
        fitted = stored.predict(rows,num_threads=2)
        median = np.array([np.median(fitted[rows[:,NAMES.index("asset")]==a]) for a in range(len(ASSETS))])
        use = (DATES>=start)&(DATES<stop)
        for q,panel in panels.items():
            r = stored.predict(panel[use].reshape(-1,len(names)),num_threads=2).reshape(base[q][use].shape)
            out[q][use] = veto(base[q][use],r,median)
            if q=="USDC":
                rank[use] = r
        models.append([m,end,len(pairs),int((out["USDC"][use]>0).sum()),*median,digest(path)])
        print(*models[-1][:4],flush=True)
    check(before==extra_sources() and all(np.isfinite(s).all() for s in out.values()),"Incomplete run")
    path = folder/"scores.npz"
    np.savez_compressed(path,t=DATES,rank=rank,**out)
    save_csv(folder/"models.csv","first_month train_days pairs accepted "+" ".join(ASSETS)+" sha",models)
    atomic(folder/"training.json",json.dumps(dict(spec=rules,params=PARAMS,fields=names,trees=60,lightgbm=lgb.__version__,
           sources=VERSION,trainer=before,manifest=digest(CONTROL/"manifest.json"),scores=digest(path)),indent=2))


if __name__=="__main__":
    train(OUT,sources,SPEC,symmetric)
