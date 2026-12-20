"""Portfolio replay, validation and calibration on identical opportunity dates."""
import numpy as np
from split42 import (BASE, OUT, SPEC, ASSETS, DAY, END, LAST, PLAN, LEFT, RIGHT, sources,
                     digest, load, months, score, stamp, targets, verify, save_csv)
from replay40 import replay
from verify40 import read, main as audit


def calibration():
    meta = verify()
    fractions,gross,net = [],[],[]
    for m in months(PLAN["start"][:7],END):
        with load(meta,"USDC",m) as block:
            y = block["y"]
            f,g = targets(block["day"],y)
            fractions.append(f)
            gross.append(g)
            net.append(y)
    frac,move,actual = map(np.concatenate,(fractions,gross,net))
    with np.load(OUT/"scores.npz",allow_pickle=False) as pred,np.load(BASE/"scores.npz",allow_pickle=False) as old:
        days = pred["t"]
        np.testing.assert_array_equal(days,np.arange(LEFT,RIGHT,DAY))
        np.testing.assert_array_equal(days,old["t"])
        baseline,new = old["USDC"],pred["USDC"]
        size,trend = pred["USDC_size"],pred["USDC_move"]
        np.testing.assert_allclose(score(size,trend),new)
    if actual.shape!=new.shape or new.shape!=(len(days),LAST,len(ASSETS)):
        raise ValueError("Wrong opportunity dates")
    rows = []
    for name,p in (("40",baseline),("42",new)):
        winner = p.argmax(2)
        mask = (np.arange(len(ASSETS))==winner[:,:,None])&(p>0)
        for label,valid in (("all",days>=LEFT),("2025",days<stamp("2026-01-01")),("2026",days>=stamp("2026-01-01"))):
            use = mask & valid[:,None,None]
            if not use.any():
                continue
            f = frac[use]
            observed = np.average(move[use],weights=f) if f.sum()>0 else None
            rows.append([name,label,int(use.sum()),int(use.any((1,2)).sum()),int(np.count_nonzero(f)),
                         p[use].mean(),actual[use].mean(),size[use].mean(),f.mean(),
                         np.average(trend[use],weights=size[use]) if size[use].sum()>0 else None,observed,
                         np.abs(size[use]-f).mean()])
    save_csv(OUT/"calibration.csv","selection period signals days filled predicted_net_bp actual_net_bp size42 actual_size gross42_bp actual_gross_bp size42_mae",rows)


def main():
    if digest(BASE/"scores.npz")!=SPEC["baseline_scores"]:
        raise ValueError("Control scores changed")
    benchmark, = [r for r in read("simulation.csv") if (r["quote"],r["scenario"])==("USDC","normal")]
    replay(OUT,sources(),benchmark=benchmark)
    calibration()
    audit(OUT)


if __name__=="__main__":
    main()
