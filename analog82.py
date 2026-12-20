"""Compare each USDC proposal with independent historical dates before looking up outcomes."""
import json
from pathlib import Path
import numpy as np
from history75 import NAMES,corpus,cutoff,training
from winners51 import folds,CACHE
from prints81 import (OUT as BASE,signals,DATES,ASSETS,utc,save_csv,lower_priority,
                      digest,atomic,check)

OUT = Path("reports/analog82")
SPEC = json.loads(Path("plan82.json").read_text())
FIELDS = tuple(i for i,f in enumerate(NAMES) if f not in ("asset","usdc"))


def parent():
    record = BASE/"result.json"
    check(digest(record)==SPEC["parent"],"Changed model 81")
    meta = json.loads(record.read_text())
    for f,h in meta["sources"].items():
        check(digest(Path(f))==h,"Changed code")
    for f,h in meta["files"].items():
        check(digest(BASE/f)==h,"Changed inputs")
    return signals()


def nearest(history,queries,k):
    n,m,width = history.shape
    if not 0<k<=n or not (np.isfinite(history).all() and np.isfinite(queries).all()):
        raise ValueError("Invalid history")
    flat = history.reshape(-1,width).astype(float)
    scale = flat.std(0)
    scale[scale==0] = 1.
    flat /= scale
    norm = np.einsum("ij,ij->i",flat,flat)
    for begin in range(0,len(queries),32):
        x = queries[begin:begin+32]/scale
        distances = (np.einsum("ij,ij->i",x,x)[:,None]+norm-2*(x@flat.T)).reshape(-1,n,m)
        for dist in distances:
            slot = dist.argmin(1)
            best = dist[np.arange(n),slot]
            idx = np.argsort(best,kind="stable")[:k]
            yield idx,slot[idx],np.sqrt(np.maximum(0.,best[idx]))


def accept(net,labels):
    return bool((labels==2).sum()>(labels==0).sum() and net.mean()>0)


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    p = parent()
    proposed = np.logical_or.reduce([v>0 for v in p.values()])
    keep = np.zeros_like(proposed)
    with corpus() as data:
        t,x,y,residual = (data[key] for key in ("t","x","y","residual"))
    np.testing.assert_array_equal(t[-len(DATES):],DATES)
    query = x[-len(DATES):]
    matches,decisions = [],[]
    for quarter,start,stop in folds():
        n = cutoff(t,start)
        cut,labels,_ = training(y,residual,n)
        days = (DATES>=start)&(DATES<stop)
        for a,name in enumerate(ASSETS):
            d,i = np.where(proposed[:,:,a]&days[:,None])
            if not len(d):
                continue
            history = np.take(x[:n,:,a],FIELDS,axis=-1)
            values = np.take(query[d,i,a],FIELDS,axis=-1)
            for day,slot,(idx,j,dist) in zip(d,i,nearest(history,values,SPEC["days"]),strict=True):
                outcomes = y[idx,j,a]
                classes = labels[idx,j,a]
                ok = accept(outcomes,classes)
                keep[day,slot,a] = ok
                key = [utc(int(DATES[day]+slot*900000)),name]
                decisions.append([*key,quarter,utc(int(t[n-1]))[:10],cut,(classes==2).sum(),
                                  (classes==0).sum(),outcomes.mean(),int(ok)])
                for rank,(u,v,r) in enumerate(zip(idx,j,dist),1):
                    matches.append([*key,rank,utc(int(t[u]+v*900000)),"USDC" if x[u,v,a,-1] else "USDT",
                                    r,y[u,v,a],classes[rank-1]])
        print(quarter,n,int(proposed[days].sum()),int(keep[days].sum()),flush=True)
    check(len(decisions)==proposed.sum() and len(matches)==SPEC["days"]*len(decisions),"Missing records")
    save_csv(OUT/"decisions.csv","decision asset quarter last_fit cut_bp wins losses mean_bp keep",decisions)
    save_csv(OUT/"matches.csv","decision asset rank past quote distance net_bp label",matches)
    np.savez_compressed(OUT/"mask.npz",t=DATES,keep=keep)
    paths = [Path(f) for f in ("plan82.json","analog82.py","tails68.py","plan68.json","history75.py","winners51.py")]
    paths.append(CACHE/"manifest.json")
    atomic(OUT/"training.json",json.dumps(dict(spec=SPEC,features=[NAMES[i] for i in FIELDS],
           sources={str(f):digest(f) for f in paths},
           files={f:digest(OUT/f) for f in ("decisions.csv","matches.csv","mask.npz")}),indent=2))


if __name__=="__main__":
    main()
