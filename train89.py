"""Fit the first 125 USDC and the marginal remaining 875 USDC on prior days only."""
from pathlib import Path
import json
import numpy as np
from flow89 import OUT,CACHE,SPEC,FIELDS,EXTRA,ASSETS,DAY,LAST,stamp,digest,atomic,lower_priority,check
from market import utc
from winners51 import folds,DATES
from periodic27 import PARAMS
from report import save_csv

CONFIG = dict(PARAMS,num_threads=4)
WIDTH = {"base":len(FIELDS),"flow":len(FIELDS)+len(EXTRA)}
ARMS = ("base","flow","flow125")


def panel():
    info = json.loads((OUT/"data.json").read_text())
    check(info["spec"]==SPEC and tuple(info["fields"])==FIELDS+EXTRA,"Changed experiment")
    for path,h in info["inputs"].items():
        check(digest(Path(path))==h,"Stale data")
    path = CACHE/"panel.npz"
    check(digest(path)==info["sha"],"Bad data")
    with np.load(path,allow_pickle=False) as data:
        return data["t"],data["x"],data["y"]


def cutoff(t,start):
    if start%DAY or np.any(t%DAY) or np.any(np.diff(t)!=DAY):
        raise ValueError("Broken calendar")
    end = int(np.searchsorted(t,start-DAY))
    if end<250 or t[end-1]+DAY>=start:
        raise ValueError("Insufficient history")
    return end


def scale(x):
    return np.maximum(x[...,FIELDS.index("atr14")].astype(float),.003)


def labels(y,risk):
    if y.shape!=(*risk.shape,2) or not np.isfinite(y).all() or not (risk>0).all():
        raise ValueError("Invalid training input")
    return np.stack((y[...,0]/125,(y[...,1]-y[...,0])/875),axis=-1)/risk[...,None]


def dollars(values,risk):
    first = values[...,0]*risk*125
    return np.stack((first,first+values[...,1]*risk*875),axis=-1)


def choose(values,small=False):
    if values.shape[-2:]!=(len(ASSETS),2) or not np.isfinite(values).all():
        raise ValueError("Invalid estimates")
    large = (values[...,1]>values[...,0])& (not small)
    preferred = np.where(large,values[...,1],values[...,0])
    winner = preferred.argmax(-1)[...,None]==np.arange(len(ASSETS))
    scores = np.where(winner&(preferred>0),preferred,0.)
    return scores,np.where(scores>0,np.where(large,1000,125),0).astype(np.int16)


def main():
    import lightgbm as lgb
    lower_priority()
    t,x,y = panel()
    np.testing.assert_array_equal(t[-len(DATES):],DATES)
    risk = scale(x)
    panels = {k:np.full((len(DATES),LAST,len(ASSETS),2),np.nan) for k in WIDTH}
    rows = []
    for m,start,stop in folds():
        end = cutoff(t,start)
        target = labels(y[:end],risk[:end])
        use = (DATES>=start)&(DATES<stop)
        test = (t>=start)&(t<stop)
        np.testing.assert_array_equal(t[test],DATES[use])
        for arm,n in WIDTH.items():
            names = (FIELDS+EXTRA)[:n]
            data = lgb.Dataset(np.ascontiguousarray(x[:end,...,:n]).reshape(-1,n),label=target[...,0].ravel(),
                               feature_name=list(names),categorical_feature=["asset"])
            pred = np.zeros_like(panels[arm][use])
            features = np.ascontiguousarray(x[test,...,:n]).reshape(-1,n)
            for h,name in enumerate(("first","increment")):
                if h:
                    data.set_label(target[...,h].ravel())
                model = lgb.train(CONFIG,data,num_boost_round=SPEC["trees"])
                path = OUT/f"{arm}-{m}-{name}.txt"
                model.save_model(str(path))
                fitted = lgb.Booster(model_file=str(path))
                check(fitted.feature_name()==list(names),"Model schema mismatch")
                pred[...,h] = fitted.predict(features,num_threads=4).reshape(-1,LAST,len(ASSETS))
                rows.append([m,arm,name,utc(int(t[end-1]))[:10],end,int(target[...,h].size),n,digest(path)])
                del model,fitted
            panels[arm][use] = dollars(pred,risk[test])
            del data
        print(m,end,*(int((choose(v[use])[0]>0).sum()) for v in panels.values()),flush=True)
    check(all(np.isfinite(v).all() for v in panels.values()),"Missing predictions")
    path = OUT/"predictions.npz"
    np.savez_compressed(path,t=DATES,**panels)
    save_csv(OUT/"models.csv","quarter arm label last_fit days examples fields sha",rows)
    meta = dict(spec=SPEC,params=CONFIG,version=lgb.__version__,inputs=digest(OUT/"data.json"),
                models=digest(OUT/"models.csv"),sha=digest(path),code=digest(Path(__file__)))
    atomic(OUT/"training.json",json.dumps(meta,indent=2))


if __name__=="__main__":
    main()
