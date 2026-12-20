"""Export the last training fold for inspection, keeping realized outcomes separate."""
import numpy as np
from tails68 import (corpus,ASSETS,NAMES,folds,training,selection,save_csv,utc,check,digest,atomic)
from weights69 import OUT,weights
from verify40 import read,compare
import json


def main():
    month,start,_ = list(folds())[-1]
    with corpus() as data:
        t,x,y,residual = (data[k] for k in ("t","x","y","residual"))
    end = int(selection(t,start).sum())
    cut,c,_ = training(y,residual,end)
    w = weights(c)
    model = read("models.csv",OUT)[-1]
    check(model["first_month"]==month,"Wrong fold")
    compare(model["cut_bp"],cut)
    features,targets = [],[]
    for d,i,a in np.argwhere(c!=1):
        r = x[d,i,a]
        key = ["USDC" if r[-1] else "USDT",utc(int(t[d])+int(i)*900000),ASSETS[a]]
        features.append([*key,*r])
        targets.append([*key,"win" if c[d,i,a]==2 else "loss_or_residual",
                        y[d,i,a],int(residual[d,i,a]),w[d,i,a]])
    files = ("contexts.csv","outcomes.csv")
    fields = ["asset_code" if name=="asset" else name for name in NAMES]
    save_csv(OUT/files[0],"quote decision asset "+" ".join(fields),features)
    save_csv(OUT/files[1],"quote decision asset class net_bp residual training_weight",targets)
    counts = {}
    for k,name in ((2,"wins"),(0,"losses")):
        counts[name] = dict(examples=int((c==k).sum()),days=int((c==k).any((1,2)).sum()),
                            asset_days=int((c==k).any(1).sum()))
        compare(model[name],counts[name]["examples"])
    info = dict(training_through=utc(int(t[end-1]))[:10],cut_bp=cut,counts=counts,
                files={f:digest(OUT/f) for f in files})
    atomic(OUT/"library.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
