"""Check directional ranking and portfolio results independently."""
from pathlib import Path
import json
import numpy as np
from minute55 import OUT,PREVIOUS,DATES,ASSETS,LEFT,sources,extra,NAMES
from ungroup53 import pairs
from winners51 import folds,corpus,save_csv,atomic,digest
from replay40 import replay
from verify40 import read,main as audit
from attribution44 import evaluate,intervals
from market import stamp


def main():
    benchmark, = [r for r in read("simulation.csv",PREVIOUS) if r["quote"]=="USDC" and r["scenario"]=="normal"]
    replay(OUT,sources(),benchmark=benchmark)
    audit(OUT)
    evaluate((("55",OUT),),OUT/"attribution")
    with corpus() as data:
        t = data["t"]
        c,x = data["classes"][t>=LEFT],data["x"][t>=LEFT]
    with np.load(PREVIOUS/"scores.npz",allow_pickle=False) as old,np.load(OUT/"scores.npz",allow_pickle=False) as new:
        np.testing.assert_array_equal(new["t"],DATES)
        p,q = old["rank"],new["rank"]
    w,l = (tuple(ids.T) for ids in np.array(pairs(c,x,DATES)).transpose(1,0,2))
    def hit(r):
        return (r[w]>r[l])+.5*(r[w]==r[l])
    a,b = hit(p),hit(q)
    summary = []
    for label,start,stop in [("all",DATES[0],DATES[-1]+1),*folds()]:
        sel = (DATES[w[0]]>=start)&(DATES[w[0]]<stop)
        summary.append([label,int(sel.sum()),a[sel].mean(),b[sel].mean(),int((a[sel]>b[sel]).sum()),
                        int((a[sel]<b[sel]).sum())])
    save_csv(OUT/"rank.csv","start pairs baseline enhanced worse better",summary)
    def daily(folder):
        rows = [r for r in read("days.csv",folder) if r["quote"]=="USDC" and r["scenario"]=="normal"]
        np.testing.assert_array_equal([stamp(r["day"]) for r in rows],DATES)
        return np.array([float(r["net"]) for r in rows])
    original,enhanced = daily(PREVIOUS),daily(OUT)
    delta = enhanced-original
    _,bounds,_ = intervals(np.column_stack((np.ones(len(DATES)),delta)))
    gate = json.loads((OUT/"result.json").read_text())["passed"]
    report = dict(passed=bool(gate and b.mean()>a.mean()),days_changed=int((np.abs(delta)>1e-8).sum()),
                  delta=float(delta.sum()),interval=(bounds[:,0]*len(DATES)).tolist(),
                  old_accuracy=float(a.mean()),new_accuracy=float(b.mean()),source=digest(Path(__file__)))
    atomic(OUT/"comparison.json",json.dumps(report,indent=2))
    print(report)


if __name__=="__main__":
    main()
