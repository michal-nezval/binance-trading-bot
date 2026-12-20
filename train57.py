"""Expanding, time-separated regressions for incremental liquidation value."""
from pathlib import Path
import json
import numpy as np
from exit57 import (SPEC,CACHE,OUT,MONTHS,DAY,NAMES,sources,digest,save_csv,atomic,lower_priority,
                    check,utc,stamp)
from winners51 import folds,LEFT,RIGHT
from periodic27 import PARAMS

CONFIG = dict(PARAMS,num_threads=4)


def version():
    return {**sources(),**{str(p):digest(p) for p in (CACHE/"manifest.json",Path("train57.py"),
            Path("winners51.py"),Path("periodic27.py"))}}


def sample():
    meta = json.loads((CACHE/"manifest.json").read_text())
    check(meta["sources"]==sources() and tuple(meta["fields"])==NAMES,"Stale exit corpus")
    x,e = [],[]
    for m in MONTHS:
        p = CACHE/(m+".npz")
        check(digest(p)==meta["files"][m]["sha"],"Changed event archive")
        with np.load(p,allow_pickle=False) as data:
            x.append(data["x"])
            e.append(data["events"])
    x,e = np.concatenate(x),np.concatenate(e)
    check(x.shape==(len(e),len(NAMES)) and e.shape[1]==8 and np.isfinite(x).all()
          and np.isfinite(e).all() and (np.diff(e[:,0])>=0).all(),"Invalid examples")
    check(np.all(e[:,3]>e[:,1]*15) and np.all(e[:,3]%5==0) and np.all(e[:,2]==x[:,0]),"Event clock")
    return x,e


def split(t,start,stop):
    train,test = t+DAY<start,(t>=start)&(t<stop)
    check(not (train&test).any() and len(np.unique(t[train]))>=1000 and test.any(),"Insufficient dates")
    return train,test


def main():
    import lightgbm as lgb
    lower_priority()
    before = version()
    x,e = sample()
    t = e[:,0].astype(np.int64)
    delta = e[:,5]-e[:,4]
    score = np.full(len(x),np.nan)
    rows,models = [],{}
    for m,start,stop in folds():
        train,test = split(t,start,stop)
        ds = lgb.Dataset(x[train],label=delta[train],feature_name=list(NAMES),categorical_feature=["asset","usdc"])
        model = lgb.train(CONFIG,ds,num_boost_round=80)
        path = OUT/f"model-{m}.txt"
        model.save_model(str(path))
        models[m] = digest(path)
        fitted = lgb.Booster(model_file=str(path))
        score[test] = fitted.predict(x[test],num_threads=4)
        early = test&(score>0)
        rows.append([m,utc(int(t[train][-1]))[:10],int(train.sum()),int(test.sum()),int(early.sum()),
            float(delta[test].mean()),float(np.where(early[test],delta[test],0.).mean()),
            int((early&(delta>0)).sum()),int((early&(delta<0)).sum())])
        print(*rows[-1],flush=True)
        del ds,model,fitted
    use = (t>=LEFT)&(t<RIGHT)
    np.testing.assert_array_equal(np.isfinite(score),use)
    check(before==version(),"Changed inputs")
    save_csv(OUT/"folds.csv","quarter last_train train test sold always_bp model_bp improved worse",rows)
    stats = []
    for label,mask in (("initial",t+DAY<LEFT),("test",use),("sold",use&(score>0)),("held",use&(score<=0))):
        stats.append([label,int(mask.sum()),len(np.unique(t[mask])),int((delta[mask]>0).sum()),
            int((e[mask,4]>0).sum()),int((e[mask,4]>=100).sum()),int((e[mask,4]<=-100).sum()),
            int(e[mask,6].sum()),int(e[mask,7].sum()),float(delta[mask].mean())])
    save_csv(OUT/"inventory.csv","sample events days better_if_sold recovered large_wins large_losses residual_old residual_early mean_delta_bp",stats)
    np.savez(CACHE/"test.npz",events=e[use],score=score[use])
    atomic(OUT/"training.json",json.dumps(dict(spec=SPEC,params=CONFIG,rounds=80,version=before,
        models=models,lightgbm=lgb.__version__,test=digest(CACHE/"test.npz")),indent=2))
    print(stats)


if __name__=="__main__":
    main()
