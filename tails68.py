"""Fit the top percentile of simulated wins against equally severe losses."""
from pathlib import Path
import json
import numpy as np
from winners51 import (CONFIG,DATES,NAMES,ASSETS,LAST,LEFT,VERSION,CONTROL,OUT as BASE,
                       lower_priority,corpus,folds,selection,values,decide,verify,dataset,
                       sources as baseline_sources,atomic,save_csv,digest,utc)
from verify40 import check

OUT = Path("reports/tails68")
SPEC = json.loads(Path("plan68.json").read_text())


def sources():
    paths = (Path(__file__).name,"plan68.json",str(BASE/"scores.npz"))
    return {**baseline_sources(),**{f:digest(Path(f)) for f in paths}}


def labels(y,residual,cut):
    if not np.isfinite(cut) or cut<=0 or not np.isfinite(y).all() or y.shape!=residual.shape:
        raise ValueError("Invalid training outcomes")
    return np.where(residual|(y<=-cut),0,np.where(y>=cut,2,1)).astype(np.uint8)


def training(y,residual,end):
    cut = float(np.quantile(y[:end],SPEC["quantile"]))
    classes = labels(y[:end],residual[:end],cut)
    return cut,classes,values(classes,y[:end])


def train_models(OUT,sources,spec,weights=None):
    import lightgbm as lgb
    lower_priority()
    before = sources()
    check(before[str(BASE/"scores.npz")]==SPEC["baseline"],"Changed model 51")
    OUT.mkdir(exist_ok=True,parents=True)
    with corpus() as data:
        t,x,y,residual = (data[k] for k in ("t","x","y","residual"))
    np.testing.assert_array_equal(t[t>=LEFT],DATES)
    clock,z,_ = dataset(verify(),"USDT")
    np.testing.assert_array_equal(clock[clock>=LEFT],DATES)
    primary = x[t>=LEFT]
    panels = {"USDC":primary,"USDT":np.concatenate((z[clock>=LEFT],np.zeros_like(primary[...,:1])),axis=3)}
    shape = primary.shape[:-1]
    out = {q:np.full(shape,np.nan) for q in panels}
    prob = np.full((*shape,3),np.nan)
    rows = []
    for month,start,stop in folds():
        end = int(selection(t,start).sum())
        cut,c,means = training(y,residual,end)
        train = lgb.Dataset(x[:end].reshape(-1,len(NAMES)),label=c.ravel(),
                            weight=None if weights is None else weights(c).ravel(),
                            feature_name=list(NAMES),categorical_feature=["asset","usdc"])
        model = lgb.train(CONFIG,train,num_boost_round=80)
        path = OUT/f"model-{month}.txt"
        model.save_model(str(path))
        stored = lgb.Booster(model_file=str(path))
        use = (DATES>=start)&(DATES<stop)
        for q,panel in panels.items():
            p = stored.predict(panel[use].reshape(-1,len(NAMES)),num_threads=4).reshape(-1,LAST,len(ASSETS),3)
            if q=="USDC":
                prob[use] = p
            out[q][use] = decide(p,means)
        rows.append([month,utc(t[end-1])[:10],c.size,cut,*np.bincount(c.ravel()),*means,digest(path)])
        print(*rows[-1][:7],flush=True)
        del train,model,stored
    check(before==sources() and all(np.isfinite(v).all() for v in out.values()),"Incomplete run")
    path = OUT/"scores.npz"
    np.savez_compressed(path,t=DATES,prob=prob,**out)
    save_csv(OUT/"models.csv","first_month last_training_day examples cut_bp losses other wins mean_loss mean_other mean_win sha",rows)
    atomic(OUT/"training.json",json.dumps(dict(spec=spec,params=CONFIG,rounds=80,lightgbm=lgb.__version__,
           sources=VERSION,trainer=before,scores=digest(path),fields=NAMES,manifest=digest(CONTROL/"manifest.json")),indent=2))


if __name__=="__main__":
    train_models(OUT,sources,SPEC)
