"""Reconcile opportunity labels by explicit follow-on trades and evaluate both account policies."""
from pathlib import Path
import json
import numpy as np
from wide78 import (BASE,HISTORY,OUT,ARMS,DATES,LEFT,corpus,digest,atomic,read,save_csv,check,stamp,
                    lower_priority,sources,joint,marginal)
from replay40 import replay
from verify40 import main as audit,compare
from attribution44 import intervals


def verify_labels():
    with corpus() as data:
        start = data["t"]>=stamp("2023-01-01")
        y,last = data["y"][start],data["last"][start]
    with np.load(HISTORY/"earlier.npz") as old,np.load(BASE/"scores.npz") as new:
        scores = np.concatenate((old["scores"],new["USDC"]))
    adv,values = marginal(y,last,scores)
    checked = 0
    for d in range(len(y)):
        base = np.flatnonzero(scores[d].max(1)>0)
        if not len(base):
            np.testing.assert_array_equal(y[d],adv[d])
            continue
        # Determine continuation at each free quarter by scanning actual trades forwards.
        future = []
        for i in range(y.shape[1]+1):
            locked = 15*i-1
            gain = 0.
            for j in base:
                if 15*int(j)<=locked:
                    continue
                a = scores[d,j].argmax()
                gain += y[d,j,a]
                locked = max(locked,int(last[d,j,a]))
            future.append(gain)
        np.testing.assert_allclose(future,values[d],atol=1e-8,rtol=0.)
        for i in range(y.shape[1]):
            for a in range(y.shape[2]):
                free = i+1
                while free<len(future)-1 and free*15<=last[d,i,a]:
                    free += 1
                compare(adv[d,i,a],y[d,i,a]+future[free]-future[i+1])
        checked += 1
    return dict(examples=int(y.size),days_with_proposals=checked,changed=int((np.abs(y-adv)>1e-7).sum()))


def normal(folder):
    rows = [r for r in read("days.csv",folder) if r["quote"]=="USDC" and r["scenario"]=="normal"]
    np.testing.assert_array_equal(DATES,[stamp(r["day"]) for r in rows])
    return np.array([float(r["net"]) for r in rows])


def main():
    lower_priority()
    before = sources()
    facts = verify_labels()
    with np.load(OUT/"single/scores.npz") as direct,np.load(OUT/"advantage/scores.npz") as adjusted,np.load(OUT/"joint/scores.npz") as final:
        for q in ("USDC","USDT"):
            np.testing.assert_array_equal(joint(direct[q],adjusted[q]),final[q])
    for arm in ARMS:
        replay(OUT/arm,before)
    for arm in ARMS:
        audit(OUT/arm)
    check(before==sources(),"Changed models")
    base,single,proposed = map(normal,(BASE,OUT/"single",OUT/"joint"))
    metrics = [proposed,proposed-base,proposed-single]
    _,bounds,n = intervals(np.column_stack([np.ones(len(DATES)),*metrics]))
    rows = [[label,x.sum(),x[DATES>=stamp("2026-01-01")].sum(),*(len(DATES)*bounds[:,j]),n]
            for j,(label,x) in enumerate(zip(("net","vs_68","vs_single"),metrics))]
    save_csv(OUT/"intervals.csv","metric net net_2026 lo hi draws",rows)
    six = json.loads((OUT/"joint/result.json").read_text())["passed"]
    passed = six and all(min(r[1:4])>0 for r in rows)
    record = dict(passed=bool(passed),labels=facts,gates=six,review=digest(Path(__file__)),
                  inputs={s:digest(OUT/s/"scores.npz") for s in (*ARMS,"advantage")})
    atomic(OUT/"result.json",json.dumps(record,indent=2))
    print(facts,rows)


if __name__=="__main__":
    main()
