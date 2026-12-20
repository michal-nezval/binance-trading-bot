"""BTC-only timing experiment with prior-volatility normalized price movement."""
from pathlib import Path
import json
import numpy as np
from split42 import (ASSETS, CACHE, DAY, END, FIELDS, LAST, PLAN, VERSION, LEFT, RIGHT, PARAMS,
                     atomic, dataset, digest, following, labels, lower_priority, months, score,
                     stamp, save_csv, train_rows, utc, verify, SPEC as CONTROL)

OUT = Path("reports/timing45")
RULES = json.loads(Path("plan45.json").read_text())
BTC = ASSETS.index("BTC")
LOCAL = tuple(k for k in FIELDS if k not in ("asset","btc_hour","btc_day"))
SHARED = ("r15","r60","r240","r1440","atr14","bollinger_z","volume_trend","buy_share","flow_hour")
NAMES = LOCAL+tuple("median_"+k for k in SHARED)
CONFIG = dict(PARAMS,num_leaves=8,min_data_in_leaf=200)


def sources():
    return {f:digest(Path(f)) for f in ("timing45.py","plan45.json","walk40.py","split42.py","periodic27.py")}


def inputs(x):
    if x.shape[1:]!=(LAST,len(ASSETS),len(FIELDS)) or not np.isfinite(x).all():
        raise ValueError("Invalid features")
    btc = x[:,:,BTC,:]
    medians = [np.median(x[:,:,:,FIELDS.index(k)],axis=2) for k in SHARED]
    data = np.concatenate((btc[:,:,[FIELDS.index(k) for k in LOCAL]],np.stack(medians,axis=2)),axis=2)
    scale = np.maximum(10.,1e4*btc[:,:,FIELDS.index("atr14")].astype(float))
    return data,scale


def exclusive(net):
    if net.ndim!=2 or net.shape[1]!=LAST or not np.isfinite(net).all():
        raise ValueError("Invalid score")
    result = np.zeros((*net.shape,len(ASSETS)))
    result[:,:,BTC] = net
    return result


def train(out,source_fn,rules,extra=None,*,btc_targets=None):
    lower_priority()
    import lightgbm as lgb
    meta = verify()
    original = source_fn()
    sha = digest(CACHE/"manifest.json")
    if sha!=CONTROL["baseline_manifest"]:
        raise ValueError("Historical inputs changed")
    out.mkdir(exist_ok=True,parents=True)
    t,x,y = dataset(meta,"USDC")
    if btc_targets is None:
        fraction,gross = labels(meta,t,y)
        weights,movement = fraction[:,:,BTC],gross[:,:,BTC]
    else:
        weights,movement = btc_targets(meta,t,y)
        if (weights.shape!=y.shape[:2] or movement.shape!=weights.shape or
                not np.isfinite(weights).all() or not np.isfinite(movement).all() or
                np.any((weights<0)|(weights>1))):
            raise ValueError("Invalid alternative timing labels")
    x,scale = inputs(x)
    u,z,_ = dataset(meta,"USDT")
    z,zscale = inputs(z)
    names = NAMES
    valid = np.ones_like(scale,dtype=bool)
    transfer_valid = np.ones_like(zscale,dtype=bool)
    if extra is not None:
        more,values,valid = extra(t)
        other,transfer,transfer_valid = extra(u)
        if more!=other or valid.shape!=scale.shape or transfer_valid.shape!=zscale.shape:
            raise ValueError("Misaligned external data")
        x = np.concatenate((x,values),axis=2)
        z = np.concatenate((z,transfer),axis=2)
        names = names+more
    target = movement/scale
    days = np.arange(LEFT,RIGHT,DAY,dtype=np.int64)
    output = {q:np.full((len(days),LAST),np.nan) for q in ("USDC","USDT")}
    records = []
    for month in months(PLAN["start"][:7],END):
        start,stop = stamp(month+"-01"),stamp(following(month)+"-01")
        fit = train_rows(t,start)
        used = fit[:,None] & (weights>0) & valid
        data = lgb.Dataset(x[used],label=target[used],weight=weights[used],feature_name=list(names))
        model = lgb.train(CONFIG,data,num_boost_round=100)
        path = out/f"model-{month}.txt"
        model.save_model(str(path))
        stored = lgb.Booster(model_file=str(path))
        use = (days>=start)&(days<stop)
        counts = []
        for q,clock,values,s,eligible in (("USDC",t,x,scale,valid),("USDT",u,z,zscale,transfer_valid)):
            ids = (clock>=start)&(clock<stop)
            np.testing.assert_array_equal(clock[ids],days[use])
            prediction = stored.predict(values[ids].reshape(-1,len(names)),num_threads=2)
            gross_bp = prediction.reshape(-1,LAST)*s[ids]
            output[q][use] = np.where(eligible[ids],score(1.,gross_bp),0.)
            counts.append(int((output[q][use]>0).sum()))
        records.append([month,utc(t[fit][0])[:10],utc(t[fit][-1])[:10],int(fit.sum()),
                        int(used.sum()),*counts,digest(path)])
        print(*records[-1][:-1],flush=True)
    if original!=source_fn():
        raise ValueError("Changed source")
    file = out/"scores.npz"
    np.savez_compressed(file,t=days,**{q:exclusive(v) for q,v in output.items()})
    save_csv(out/"models.csv","month first last days filled usdc_positive usdt_positive sha",records)
    atomic(out/"training.json",json.dumps(dict(params=CONFIG,trees=100,lightgbm=lgb.__version__,
           sources=VERSION,trainer=original,manifest=sha,spec=rules,scores=digest(file),fields=names),indent=2))


if __name__=="__main__":
    train(OUT,sources,RULES)
