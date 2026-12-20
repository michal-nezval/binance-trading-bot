"""Separate repeated overlapping signals from actual entries. Never sum their returns."""
from collections import Counter
import numpy as np
from tails68 import OUT,ASSETS,DATES,LEFT,corpus,folds,labels,check,save_csv,utc
from review56 import normal,best
from verify40 import read


def overlap(OUT=OUT):
    with np.load(OUT/"scores.npz",allow_pickle=False) as data:
        signals = best(data["USDC"])
    with corpus() as data:
        use = data["t"]>=LEFT
        y,residual = data["y"][use],data["residual"][use]
    target = np.full(y.shape,-1,dtype=int)
    for (_,start,stop),record in zip(folds(),read("models.csv",OUT),strict=True):
        test = (DATES>=start)&(DATES<stop)
        target[test] = labels(y[test],residual[test],float(record["cut_bp"]))
    trades = {r["decision"]:r for r in normal(OUT,"trades.csv")}
    current = None
    counts = Counter()
    rows = []
    for d,i,a in np.argwhere(signals):
        when = utc(int(DATES[d])+int(i)*900000)
        if when in trades:
            check(current is None or current["last_attempt"]<when,"Concurrent entries")
            current = trades.pop(when)
            check(current["asset"]==ASSETS[a],"Different choice")
            state = "entered"
        else:
            check(current is not None and when<=current["last_attempt"],"Unexplained missed entry")
            state = "same" if ASSETS[a]==current["asset"] else "other"
        outcome = int(target[d,i,a])
        check(outcome>=0,"Missing label")
        counts[state,outcome]+=1
        rows.append([when,ASSETS[a],state,current["decision"],current["asset"],current["last_attempt"],
                     outcome,y[d,i,a],current["net"] if state=="entered" else None])
    check(not trades,"Lost entry")
    save_csv(OUT/"overlap.csv","decision asset state position held until label isolated_bp realized_net",rows)
    print(counts)
    print(Counter(r[0][:10] for r in rows if r[6]==2).most_common(10))


if __name__=="__main__":
    overlap()
