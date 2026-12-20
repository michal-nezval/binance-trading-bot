"""Use the minute panel at initial selection. Keep the 51 trainer and scores reproducible."""
from pathlib import Path
import json
import numpy as np
from winners51 import (CONFIG,DATES,NAMES,ASSETS,LAST,LEFT,VERSION,CONTROL,OUT as BASE,
                       lower_priority,corpus,folds,selection,values,decide,verify,dataset,
                       sources as baseline_sources,atomic,save_csv,digest)
from minute55 import CACHE,extra
from verify40 import check

OUT = Path("reports/select56")
RULES = json.loads(Path("plan56.json").read_text())


def sources():
    paths = [Path(p) for p in ("select56.py","plan56.json","minute55.py","plan55.json")]
    paths.extend([BASE/"scores.npz",CACHE/"features.npz"])
    return {**baseline_sources(),**{str(f):digest(f) for f in paths}}


def main():
    import lightgbm as lgb
    lower_priority()
    before = sources()
    check(before[str(BASE/"scores.npz")]==RULES["baseline"],"Changed model 51")
    check(before[str(CACHE/"features.npz")]==RULES["minute_inputs"],"Changed input")
    meta = verify()
    with corpus() as data:
        t,x,y,c = (data[k] for k in ("t","x","y","classes"))
    np.testing.assert_array_equal(t[t>=LEFT],DATES)
    names,feat,other = extra(t,DATES)
    fields = NAMES+names
    x = np.concatenate((x,feat),axis=-1)
    del feat
    clock,z,_ = dataset(meta,"USDT")
    np.testing.assert_array_equal(clock[clock>=LEFT],DATES)
    transfer = np.concatenate((z[clock>=LEFT],np.zeros_like(other[...,:1]),other),axis=-1)
    del z,other
    check(np.isfinite(x).all() and np.isfinite(transfer).all(),"Missing inputs")
    panels = {"USDC":x[-len(DATES):],"USDT":transfer}
    shape = (len(DATES),LAST,len(ASSETS))
    out = {q:np.full(shape,np.nan) for q in panels}
    prob = np.full((*shape,3),np.nan)
    OUT.mkdir(exist_ok=True,parents=True)
    rows = []
    for month,start,stop in folds():
        end = int(selection(t,start).sum())
        means = values(c[:end],y[:end])
        train = lgb.Dataset(x[:end].reshape(-1,len(fields)),label=c[:end].ravel(),
                            feature_name=list(fields),categorical_feature=["asset","usdc"])
        model = lgb.train(CONFIG,train,num_boost_round=80)
        path = OUT/f"model-{month}.txt"
        model.save_model(str(path))
        stored = lgb.Booster(model_file=str(path))
        use = (DATES>=start)&(DATES<stop)
        counts = []
        for q,panel in panels.items():
            p = stored.predict(panel[use].reshape(-1,len(fields)),num_threads=4).reshape(-1,LAST,len(ASSETS),3)
            if q=="USDC":
                prob[use] = p
            out[q][use] = decide(p,means)
            counts.append(int((out[q][use].max(2)>0).sum()))
        rows.append([month,end,*means,*counts,digest(path)])
        print(*rows[-1][:-1],flush=True)
        del train,model,stored
    check(before==sources() and all(np.isfinite(v).all() for v in out.values()),"Incomplete run")
    path = OUT/"scores.npz"
    np.savez_compressed(path,t=DATES,prob=prob,**out)
    save_csv(OUT/"models.csv","first_month days mean_loss mean_other mean_win usdc_signals usdt_signals sha",rows)
    atomic(OUT/"training.json",json.dumps(dict(spec=RULES,params=CONFIG,rounds=80,lightgbm=lgb.__version__,
           sources=VERSION,trainer=before,scores=digest(path),fields=fields,manifest=digest(CONTROL/"manifest.json")),indent=2))


if __name__=="__main__":
    main()
