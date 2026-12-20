"""Directional comparisons on unseen pairs, including the asymmetric 51 control."""
import numpy as np
from contrast52 import (ASSETS,ATR,OUT,BASE,sources,corpus,symmetric,hard_pairs,DATES,LEFT,save_csv)
from verify40 import read,main as audit
from attribution44 import evaluate,intervals
from replay40 import replay
from market import stamp


def report():
    with corpus() as data:
        t,x,c = data["t"],data["x"],data["classes"]
    x,c=x[t>=LEFT],c[t>=LEFT]
    np.testing.assert_array_equal(t[t>=LEFT],DATES)
    with np.load(OUT/"scores.npz",allow_pickle=False) as data:
        r = data["rank"]
        pred = data["USDC"]
    with np.load(BASE/"scores.npz",allow_pickle=False) as data:
        p,original = data["prob"],data["USDC"]
    rows = []
    for label,pairs in (("original",list(hard_pairs(c,x[...,ATR],DATES))),("symmetric",symmetric(c,x,DATES))):
        win,loss = (tuple(ids.T) for ids in np.asarray(pairs).transpose(1,0,2))
        for name,value in (("win",p[...,2]),("margin",p[...,2]-p[...,0]),("rank",r)):
            hit = (value[win]>value[loss])+.5*(value[win]==value[loss])
            counts = np.bincount(win[0],minlength=len(DATES))
            successes = np.bincount(win[0],weights=hit,minlength=len(DATES))
            for period,mask in (("all",DATES>=LEFT),("2025",DATES<stamp("2026-01-01")),("2026",DATES>=stamp("2026-01-01"))):
                mean,bounds,n = intervals(np.column_stack((counts,successes))[mask])
                rows.append([label,name,period,int(counts[mask].sum()),mean[0],*bounds[:,0],n])
    save_csv(OUT/"direction.csv","pairs model period count correct p025 p975 draws",rows)
    control = (original>0)&(np.arange(len(ASSETS))==original.argmax(2)[:,:,None])
    if np.any((pred>0)&~control):
        raise ValueError("Added a signal")
    counts = []
    for kind,mask in (("all",control),("approved",pred>0),("vetoed",control&(pred==0))):
        counts.append([kind,int(mask.sum()),int((c[mask]==2).sum()),int((c[mask]==0).sum())])
    save_csv(OUT/"filter.csv","group count large_wins large_losses",counts)


if __name__=="__main__":
    benchmark, = [r for r in read("simulation.csv",BASE) if r["quote"]=="USDC" and r["scenario"]=="normal"]
    replay(OUT,sources(),benchmark=benchmark)
    audit(OUT)
    report()
    evaluate((("52",OUT),),OUT/"attribution")
