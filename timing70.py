"""Out-of-time prediction of the incremental value of buying now versus one quarter later."""
from pathlib import Path
import json
import numpy as np
from winners51 import (DATES,ASSETS,LAST,NAMES,LEFT,corpus,folds,selection,verify,dataset,
                       lower_priority,save_csv,atomic,digest,utc)
from examples51 import CACHE as CORPUS
from minute55 import CACHE as MINUTES,extra
from periodic27 import PARAMS
from walk40 import VERSION,CACHE
from verify40 import check

OUT = Path("reports/timing70")
SPEC = json.loads(Path("plan70.json").read_text())
CONFIG = dict(PARAMS,num_threads=4)


def sources():
    files = [Path(p) for p in ("timing70.py","plan70.json","winners51.py","examples51.py",
                               "minute55.py","walk40.py","periodic27.py")]
    files += [CORPUS/"manifest.json",MINUTES/"features.npz",CACHE/"manifest.json"]
    return {**VERSION,**{str(p):digest(p) for p in files}}


def advantage(y):
    if y.ndim!=3 or y.shape[1]<2 or not np.isfinite(y).all():
        raise ValueError("Invalid daily outcomes")
    delta = y.copy()
    delta[:,:-1] -= y[:,1:]
    return delta


def panels():
    check(digest(MINUTES/"features.npz")==SPEC["minutes"],"Changed minute data")
    check(digest(CORPUS/"dataset.npz")==SPEC["examples"],"Changed examples")
    with corpus() as data:
        t,x,y = (data[k] for k in ("t","x","y"))
    np.testing.assert_array_equal(t[t>=LEFT],DATES)
    m,feat,other = extra(t,DATES)
    clock,z,_ = dataset(verify(),"USDT")
    np.testing.assert_array_equal(clock[clock>=LEFT],DATES)
    transfer = np.concatenate((z[clock>=LEFT],np.zeros_like(other[...,:1]),other),axis=-1)
    x = np.concatenate((x,feat),axis=-1)
    check(np.isfinite(x).all() and np.isfinite(transfer).all(),"Missing inputs")
    return t,x,advantage(y),transfer,NAMES+m


def main():
    import lightgbm as lgb
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    before = sources()
    t,x,y,transfer,names = panels()
    out = {q:np.full((len(DATES),LAST,len(ASSETS)),np.nan) for q in ("USDC","USDT")}
    rows = []
    for month,start,stop in folds():
        end = int(selection(t,start).sum())
        train = lgb.Dataset(x[:end].reshape(-1,len(names)),label=y[:end].ravel(),
                            feature_name=list(names),categorical_feature=["asset","usdc"])
        model = lgb.train(CONFIG,train,num_boost_round=80)
        path = OUT/f"model-{month}.txt"
        model.save_model(str(path))
        stored = lgb.Booster(model_file=str(path))
        use = (DATES>=start)&(DATES<stop)
        for q,panel in (("USDC",x[-len(DATES):]),("USDT",transfer)):
            scores = stored.predict(panel[use].reshape(-1,len(names)),num_threads=4)
            out[q][use] = scores.reshape(-1,LAST,len(ASSETS))
        rows.append([month,utc(t[end-1])[:10],end,y[:end].size,int((out["USDC"][use]>0).sum()),digest(path)])
        print(*rows[-1][:-1],flush=True)
        del train,model,stored
    check(before==sources() and all(np.isfinite(v).all() for v in out.values()),"Incomplete training")
    path = OUT/"advantages.npz"
    np.savez_compressed(path,t=DATES,**out)
    save_csv(OUT/"models.csv","first_month last_training_day days examples positive_usdc sha",rows)
    atomic(OUT/"training.json",json.dumps(dict(spec=SPEC,params=CONFIG,rounds=80,version=lgb.__version__,
           sources=before,scores=digest(path),fields=names),indent=2))


if __name__=="__main__":
    main()
