"""Causal gross-movement and participation forecasts under the unchanged account 40 policy."""
from pathlib import Path
import json
import numpy as np
from intraday40 import (ASSETS, CACHE, DAY, END, FIELDS, LAST, OUT as BASE, PLAN, TICKET,
                        VERSION, atomic, digest, following, lower_priority, months, rates, stamp, utc)
from walk40 import LEFT, RIGHT, PARAMS, dataset, load, save_csv, train_rows, verify

OUT = Path("reports/split42")
SPEC = json.loads(Path("plan42.json").read_text())


def sources():
    return {f:digest(Path(f)) for f in ("split42.py","plan42.json","walk40.py","periodic27.py")}


def targets(day,net):
    delay,share,buy,sell = rates("normal")
    volume = day[:,delay:LAST*15:15,:,1]
    fraction = np.minimum(1.,volume*share*buy/TICKET)
    if (fraction.shape!=net.shape or np.any(fraction<0) or not np.isfinite(fraction).all()
            or np.any(net[fraction==0]!=0)):
        raise ValueError("Invalid fill or unmatched payoff")
    gross = np.zeros_like(net,dtype=float)
    used = fraction>0
    gross[used] = ((1.+net[used]/fraction[used]/10000)*buy/sell-1.)*10000
    if not np.isfinite(gross).all() or np.any(gross< -10000.000001):
        raise ValueError("Invalid gross label")
    np.testing.assert_allclose(score(fraction,gross),net,rtol=1e-10,atol=1e-8)
    return fraction,gross


def score(fraction,gross):
    _,_,buy,sell = rates("normal")
    return np.clip(fraction,0.,1.)*((10000.+gross)*sell/buy-10000.)


def labels(meta,t,net):
    fractions,moves,dates = [],[],[]
    for m in months(PLAN["history"][:7],END):
        with load(meta,"USDC",m) as f:
            fraction,gross = targets(f["day"],f["y"])
        dates.append(np.arange(stamp(m+"-01"),stamp(following(m)+"-01"),DAY,dtype=np.int64))
        fractions.append(fraction)
        moves.append(gross)
    np.testing.assert_array_equal(np.concatenate(dates)[1:],t)
    fraction,gross = np.concatenate(fractions)[1:],np.concatenate(moves)[1:]
    np.testing.assert_allclose(score(fraction,gross),net,rtol=1e-10,atol=1e-8)
    return fraction,gross


def fit_pair(lgb,x,f,g,month):
    inputs = x.reshape(-1,len(FIELDS))
    filled = f.ravel()>0
    models,hashes = [],[]
    for name,X,y,w in [("size",inputs,f.ravel(),None),
                       ("move",inputs[filled],g.ravel()[filled],f.ravel()[filled])]:
        data = lgb.Dataset(X,label=y,weight=w,feature_name=list(FIELDS),categorical_feature=["asset"])
        model = lgb.train(PARAMS,data,num_boost_round=100)
        path = OUT/f"{name}-{month}.txt"
        model.save_model(str(path))
        models.append(lgb.Booster(model_file=str(path)))
        hashes.append(digest(path))
    return models,hashes


def main():
    lower_priority()
    import lightgbm as lgb
    meta = verify()
    original = sources()
    if (digest(CACHE/"manifest.json")!=SPEC["baseline_manifest"] or
            digest(BASE/"scores.npz")!=SPEC["baseline_scores"]):
        raise ValueError("Account 40 evidence changed")
    OUT.mkdir(parents=True,exist_ok=True)
    t,x,y = dataset(meta,"USDC")
    f,g = labels(meta,t,y)
    u,z,_ = dataset(meta,"USDT")
    days = np.arange(LEFT,RIGHT,DAY,dtype=np.int64)
    shape = len(days),LAST,len(ASSETS)
    output = {q+k:np.full(shape,np.nan) for q in ("USDC","USDT") for k in ("","_size","_move")}
    records = []
    for month in months(PLAN["start"][:7],END):
        start,stop = stamp(month+"-01"),stamp(following(month)+"-01")
        fit = train_rows(t,start)
        models,hashes = fit_pair(lgb,x[fit],f[fit],g[fit],month)
        use = (days>=start)&(days<stop)
        counts = []
        for q,clock,values in (("USDC",t,x),("USDT",u,z)):
            ids = (clock>=start)&(clock<stop)
            np.testing.assert_array_equal(clock[ids],days[use])
            data = values[ids].reshape(-1,len(FIELDS))
            frac,gross = [m.predict(data,num_threads=2).reshape(-1,LAST,len(ASSETS)) for m in models]
            output[q+"_size"][use] = np.clip(frac,0,1)
            output[q+"_move"][use] = gross
            output[q][use] = score(frac,gross)
            counts.append(int((output[q][use].max(2)>0).sum()))
        records.append([month,utc(t[fit][0])[:10],utc(t[fit][-1])[:10],int(fit.sum()),f[fit].size,
                        int(np.count_nonzero(f[fit])),*counts,*hashes])
        print(*records[-1][:-2],flush=True)
    if sources()!=original or not all(np.isfinite(s).all() for s in output.values()):
        raise ValueError("Incomplete or changed run")
    file = OUT/"scores.npz"
    np.savez_compressed(file,t=days,**output)
    save_csv(OUT/"models.csv","month first last days examples filled usdc_positive usdt_positive size_sha move_sha",records)
    atomic(OUT/"training.json",json.dumps(dict(params=PARAMS,trees=100,lightgbm=lgb.__version__,
           sources=VERSION,trainer=original,manifest=SPEC["baseline_manifest"],spec=SPEC,
           scores=digest(file),fields=FIELDS),indent=2))


if __name__=="__main__":
    main()
