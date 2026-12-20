"""Replay the daily UTC boundary, with observed, shuffled and shifted predictions."""
import numpy as np

from cycle26 import DEST
from drift26 import HOUR, metrics, classify
from report import save_csv


def blocks(rows, column):
    # Group by actual completion time, not signal date. Never compare unfinished outcomes.
    r = rows[rows[:,3]>0]
    h = r[:,2].astype(np.int64)//HOUR
    h -= h.min()//24*24
    days = h//24
    observed = 10000*r[:,4]/r[:,3]
    error, ref = r[:,column]-observed, r[:,6]-observed
    hours = np.bincount(np.unique(h)//24)
    return np.column_stack((np.bincount(days),hours,np.bincount(days,weights=error**2),
                            np.bincount(days,weights=ref**2),np.bincount(days,weights=error)))


def assess(data,shift=0):
    outcomes = []
    for i in range(3,len(data)):
        n,h,se,ref,e = data[i]
        old = metrics(*data[i-3:i].sum(axis=0))
        new = metrics(n,h,se+2*shift*e+n*shift**2,ref,e+n*shift)
        outcomes.append(classify(old,new))
    return len(outcomes)-outcomes.count("waiting"),outcomes.count("warning")


def main():
    with np.load(DEST/"predictions.npz",allow_pickle=False) as archive:
        rows = archive["rows"]
    scores = []
    for j,key in ((7,"base"),(8,"age")):
        data = blocks(rows,j)
        for label,offset in (("observed",0),("bias_50bps",50)):
            eligible,warnings = assess(data,offset)
            scores.append([key,label,len(data)-3,eligible,warnings,
                           warnings/eligible if eligible else None])
        rng = np.random.default_rng(26)
        shuffled = [assess(rng.permutation(data)) for _ in range(100)]
        n,w = np.sum(shuffled,axis=0)
        scores.append([key,"shuffled_days",100*(len(data)-3),n,w,w/n if n else None])
    save_csv(DEST/"monitor.csv","model scenario checks eligible warnings rate",scores)


if __name__=="__main__":
    main()
