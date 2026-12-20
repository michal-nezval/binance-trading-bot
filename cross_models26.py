"""Compare market context and abnormal activity on identical altcoin opportunities."""
import json
from pathlib import Path
from hashlib import sha256

from models26 import (START, CHECK, END, OUT, examples, inputs, months, stamp,
                      target, training, tree, lower_priority, CACHE)
from cross26 import CORR, VOLUME, OUT as CROSS
from report import atomic, save_csv
import numpy as np

FIRST = "2023-02"
KINDS = ("base","corr","volume","both")
MODELS = ("catboost","lightgbm")
ROOT = OUT/"cross"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def lookup(month):
    with np.load(CROSS/(month+".npz"),allow_pickle=False) as archive:
        if (tuple(archive["columns"])!=CORR+VOLUME or
                archive["source"].item()!=digest(Path(__file__).with_name("cross26.py"))):
            raise ValueError(f"Refresh cross26.py features for {month}")
        values = archive["values"]
        keys = archive["keys"]
    table = {tuple(key):v for key,v in zip(keys,values,strict=True)}
    if len(table)!=len(keys):
        raise ValueError("Duplicate market inputs")
    return table


def panel(month,states,excluded):
    base = examples(month,states,excluded)
    base = base[base[:,1]!=0]  # BTC supplies context only.
    table = lookup(month)
    ext = np.array([table[tuple(row[:2])] for row in base])
    valid = np.isfinite(ext).all(axis=1)
    return np.column_stack((base[valid],ext[valid])),int((~valid).sum())


def select(x,kind):
    if kind not in KINDS:
        raise ValueError(kind)
    base = x[:,:-len(CORR)-len(VOLUME)]
    corr = x[:,base.shape[1]:-len(VOLUME)]
    volume = x[:,-len(VOLUME):]
    blocks = [base]
    if kind in ("corr","both"):
        blocks.append(corr)
    if kind in ("volume","both"):
        blocks.append(volume)
    return np.column_stack(blocks)


def forecast(x,y,future):
    result = {"mean":np.full(len(future),y.mean())}
    for kind in KINDS:
        a = np.ascontiguousarray(select(x,kind))
        b = np.ascontiguousarray(select(future,kind))
        for model in MODELS:
            p = tree(model,a,y,b)
            if not np.isfinite(p).all() or p.shape!=(len(b),):
                raise ValueError("Invalid prediction")
            result[model+"_"+kind] = p
    return result


def run():
    lower_priority()
    import catboost, lightgbm
    states,excluded = inputs()
    dates = list(months(START,END))
    meta = dict(first=FIRST,check=CHECK,end=END,days=365,models=MODELS,
        versions=[np.__version__,catboost.__version__,lightgbm.__version__],
        code={f:digest(Path(__file__).with_name(f)) for f in
              ("cross_models26.py","cross26.py","models26.py","contest26.py")},
        inputs={m:[digest(CACHE/(m+".npz")),digest(CROSS/(m+".npz"))] for m in dates},
        context=digest(OUT/"context.csv"),disputed=sorted(excluded))
    raw = json.dumps(meta,sort_keys=True,indent=2)
    dest = ROOT/sha256(raw.encode()).hexdigest()[:16]
    dest.mkdir(parents=True,exist_ok=True)
    print(dest,flush=True)
    past, log = [],[]
    for month in dates:
        test,missing = panel(month,states,excluded)
        if month>=FIRST:
            train = training(np.vstack(past),stamp(month+"-01"),365)
            pred = forecast(train[:,6:],target(train),test[:,6:])
            np.savez_compressed(dest/(month+".npz"),execution=test[:,:6],
                                extra=test[:,-len(CORR)-len(VOLUME):],**pred)
            log.append([month,len(train),len(test),int((test[:,3]>0).sum()),missing])
            print(*log[-1],flush=True)
        past = (past+[test])[-13:]
    save_csv(dest/"coverage.csv","month trained predicted filled missing_cross", log)
    atomic(dest/"manifest.json",raw)


if __name__=="__main__":
    run()
