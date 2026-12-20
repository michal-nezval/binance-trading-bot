"""Fit one entry correction using prior USDT outcomes at account 31's own exits."""
from pathlib import Path
import csv
import json
import numpy as np
import math
import adjust31
import audit33
from periodic27 import (ROOT, OUT as MODELS, LIMIT, CAPITAL, STOP, STEP, BUFFER,
                        edge, costs, lower_priority, digest, atomic, save_csv, utc)
from spot_archive import DAY

OUT = Path("reports/exit38")
PLAN = json.loads(Path("plan38.json").read_text())


def exit_labels(t,p,m,f,start,*,positive_only=False):
    """All candidate entries may overlap. No future rows beyond the maturity cutoff."""
    if (len(t)==0 or np.any(np.diff(t)!=STEP) or t[-1]+120000>=start or
        not all(np.isfinite(v).all() for v in (p,m,f))):
        raise ValueError("Invalid training history or unobserved closing minute")
    best = p.argmax(1)
    maximum = p.max(1)
    gross = np.full(len(t),np.nan)
    matured = np.zeros(len(t),dtype=np.int64)
    buy,_ = costs(BUFFER)
    candidates = (t<start-PLAN["label_buffer_days"]*DAY)&(maximum>(0. if positive_only else edge()))
    for a in range(p.shape[1]):
        px,capacity,volume = f[:,a,0,:].T
        traded = (volume>0)&(px>0)
        affordable = np.minimum(CAPITAL*LIMIT,.01*capacity*buy)>=10*buy
        strong = candidates & (best==a) & traded & affordable
        # Identical to decide() for an existing position, with no fixed timeout.
        sell = traded & ((p[:,a]<=0)|(maximum-p[:,a]>edge()))
        earliest = np.flatnonzero(sell)
        ids = np.flatnonzero(strong)
        ordinary = np.r_[earliest,len(t)][np.searchsorted(earliest,ids,side="right")]
        for i,j in zip(ids,ordinary):
            risk = np.flatnonzero(traded[i+1:j] & (m[i+1:j,a]<=px[i]*(1-STOP)))
            k = i+1+risk[0] if risk.size else j
            if k<len(t):
                gross[i] = 10000*(px[k]/px[i]-1)
                matured[i] = t[k]+120000
    valid_entry = candidates & (f[np.arange(len(t)),best,0,2]>0)&(f[np.arange(len(t)),best,0,0]>0)
    valid_entry &= np.minimum(CAPITAL*LIMIT,.01*f[np.arange(len(t)),best,0,1]*buy)>=10*buy
    return t[valid_entry],maximum[valid_entry],gross[valid_entry],matured[valid_entry]


def slope(t,x,y):
    days,idx,counts = np.unique(t//DAY,return_inverse=True,return_counts=True)
    if len(days)<PLAN["min_days"] or not np.isfinite(y).all():
        return 0.
    w = 1/counts[idx]
    return float(np.clip(np.sum(w*x*y)/np.sum(w*x*x),0.,1.))


def fit(params):
    with np.load(ROOT/"history.npz",allow_pickle=False) as history, \
            np.load(MODELS/"predictions.npz",allow_pickle=False) as scores:
        t,p = scores["t"],scores["scores"]
        rows = history["t"]>=t[0]
        np.testing.assert_array_equal(t,history["t"][rows])
        m,f = history["marks"][rows],history["fills"][rows]
    scales,log = {},[]
    for start,(b,c) in params.items():
        use = (t>=start-PLAN["past_days"]*DAY)&(t+120000<start)
        signals = adjust31.apply(p[use],b,c)
        when,x,y,ends = exit_labels(t[use],signals,m[use],f[use],start)
        if np.any(ends>=start):
            raise ValueError("Outcome crossed boundary")
        n = len(np.unique(when//DAY))
        scales[start] = slope(when,x,y)
        log.append([utc(start)[:7],len(x),n,int(np.isnan(y).sum()),scales[start],
                    utc(int(ends.max())) if len(ends) and ends.max() else ""])
    save_csv(OUT/"fit.csv","month candidates days unresolved scale last_mature_utc",log)
    return scales


def filter_buys(t,p,f,scales,slip):
    starts = np.array(sorted(scales))
    idx = np.searchsorted(starts,t,side="right")-1
    if np.any(idx<0) or not np.isfinite(p).all():
        raise ValueError("No matching policy")
    factors = np.array([scales[s] for s in starts])[idx]
    eligible = factors*p.max(1)>edge(slip)
    filtered = f.copy()
    filtered[~eligible,:,:,1] = 0.
    return filtered,eligible


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    _,params = audit33.verify()
    inputs = json.loads((audit33.OUT/"inputs.json").read_text())
    if any(digest(Path(n))!=h for n,h in inputs.items()):
        raise ValueError("Inputs changed")
    scales = fit(params)
    summary,tx,checks = [],[],{}
    with (adjust31.OUT/"simulation.csv").open() as fp:
        controls = {(r["quote"],r["scenario"]):r for r in csv.DictReader(fp) if r["policy"]=="adjusted"}
    for quote in ("USDC","USDT"):
        with np.load(audit33.OUT/f"{quote}.npz",allow_pickle=False) as data:
            t,p,m,f = (data[k] for k in ("t","scores","marks","fills"))
        for name,(delay,slip) in adjust31.PLAN["scenarios"].items():
            ref = controls[quote,name]
            old_net = float(ref["net"])
            revised,eligible = filter_buys(t,p,f,scales,slip)
            row,orders = adjust31.simulate(quote,t,p,m,revised,name,"adjusted")
            if any(not eligible[(r[0]-t[0])//STEP] for r in orders):
                raise ValueError("Forbidden entry")
            row["policy"]="exit38"
            row["prior_net"]=old_net
            row["difference"]=row["net"]-old_net
            row["eligible_signals"]=int(eligible.sum())
            row["skips_including_gate"]=row.pop("missed")
            checks[quote+"-"+name] = adjust31.passed(dict(net=old_net),row)
            summary.append(row)
            tx.extend([[quote,name,*r] for r in orders])
            print(quote,name,*(row[k] for k in ("days","buys","net","net_2026","ex3","difference")),flush=True)
    save_csv(OUT/"simulation.csv"," ".join(summary[0]),[list(r.values()) for r in summary])
    save_csv(OUT/"exits.csv","quote scenario start_ms end_ms asset reason hours entry_px exit_px cost net share",tx)
    atomic(OUT/"result.json",json.dumps(dict(checks=checks,passed=all(checks.values()),
            plan=PLAN,inputs=inputs,source=digest(Path(__file__))),indent=2))


if __name__=="__main__":
    main()
