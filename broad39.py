"""Expand training coverage without changing the execution threshold or sales policy."""
from pathlib import Path
import csv
import json
import math
import numpy as np

import adjust31
import audit33
import exit38
from periodic27 import ROOT, OUT as MODELS, edge, stamp, utc, save_csv, atomic, digest, lower_priority
from spot_archive import DAY

OUT = Path("reports/broad39")
PLAN = json.loads(Path("plan39.json").read_text())


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def fit(params):
    prior = {r["month"]:r for r in read(exit38.OUT/"fit.csv")}
    with np.load(ROOT/"history.npz",allow_pickle=False) as history, \
            np.load(MODELS/"predictions.npz",allow_pickle=False) as scores:
        t,p = scores["t"],scores["scores"]
        rows = history["t"]>=t[0]
        np.testing.assert_array_equal(history["t"][rows],t)
        m,f = history["marks"][rows],history["fills"][rows]
    scales,log = {},[]
    for start,(b,c) in params.items():
        old = prior[utc(start)[:7]]
        use = (t>=start-exit38.PLAN["past_days"]*DAY)&(t+120000<start)
        signals = adjust31.apply(p[use],b,c)
        when,x,y,ends = exit38.exit_labels(t[use],signals,m[use],f[use],start,positive_only=True)
        keep = x>edge()
        baseline = exit38.slope(when[keep],x[keep],y[keep])
        if (len(np.unique(when[keep]//DAY))!=int(old["days"]) or keep.sum()!=int(old["candidates"])
                or not math.isclose(baseline,float(old["scale"]),abs_tol=1e-10)
                or np.any(ends>=start)):
            raise ValueError("Reference sample or maturity changed")
        n = len(np.unique(when//DAY))
        scales[start] = exit38.slope(when,x,y)
        log.append([old["month"],old["days"],n,old["candidates"],len(x),int(np.isnan(y).sum()),
                    baseline,scales[start],utc(int(ends.max())) if len(ends) and ends.max() else ""])
    save_csv(OUT/"fit.csv","month days38 days39 candidates38 candidates39 unresolved scale38 scale39 last_maturity",log)
    return scales


def compare(q,t,p,m,f,scales,refs):
    summary,orders,checks,monthly = [],[],{},[]
    for name,(delay,slip) in adjust31.PLAN["scenarios"].items():
        r = refs[q,name]
        revised,eligible = exit38.filter_buys(t,p,f,scales,slip)
        row,tx = adjust31.simulate(q,t,p,m,revised,name,"adjusted")
        row["policy"]="broad39"
        row["prior31_net"]=float(r["prior_net"])
        row["prior38_net"]=float(r["net"])
        row["overnight"]=sum(a//DAY!=b//DAY for a,b,*_ in tx)
        row["buys_2026"]=sum(a>=stamp("2026-01-01") for a,*_ in tx)
        row["signals_2026"]=int(eligible[t>=stamp("2026-01-01")].sum())
        row["skips_including_gate"]=row.pop("missed")
        checks[q+"-"+name] = adjust31.passed(dict(net=max(row["prior31_net"],row["prior38_net"])),row)
        if any(not eligible[np.searchsorted(t,o[0])] for o in tx):
            raise ValueError("Unexpected purchase")
        if name=="normal":
            starts = list(scales)
            for start,end in zip(starts,starts[1:]+[audit33.END]):
                ids = (t>=start)&(t<end)
                monthly.append([q,utc(start)[:7],int((p[ids].max(1)>edge()).sum()),int(eligible[ids].sum()),
                                float(p[ids].max()*scales[start]),sum(start<=o[0]<end for o in tx)])
        summary.append(row)
        orders.extend([[q,name,*o] for o in tx])
        print(q,name,*(row[k] for k in ("days","buys","buys_2026","overnight","net","net_2026","ex3")),flush=True)
    return summary,orders,checks,monthly


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    _,params = audit33.verify()
    inputs = json.loads((audit33.OUT/"inputs.json").read_text())
    if any(digest(Path(n))!=h for n,h in inputs.items()):
        raise ValueError("Prior data changed")
    scales = fit(params)
    refs = {(r["quote"],r["scenario"]):r for r in read(exit38.OUT/"simulation.csv")}
    summary,orders,checks,monthly = [],[],{},[]
    for q in (PLAN["primary"],PLAN["reference"]):
        with np.load(audit33.OUT/f"{q}.npz",allow_pickle=False) as data:
            t,p,m,f = (data[k] for k in ("t","scores","marks","fills"))
        rows,records,decisions,months = compare(q,t,p,m,f,scales,refs)
        summary.extend(rows)
        orders.extend(records)
        checks.update(decisions)
        monthly.extend(months)
    save_csv(OUT/"simulation.csv"," ".join(summary[0]),[list(r.values()) for r in summary])
    save_csv(OUT/"exits.csv","quote scenario start_ms end_ms asset reason hours entry_px exit_px cost net share",orders)
    save_csv(OUT/"months.csv","quote month before after max_bp entries",monthly)
    atomic(OUT/"result.json",json.dumps(dict(checks=checks,passed=all(checks.values()),
            intraday=all(checks.values()) and not any(r["overnight"] for r in summary),
            plan=PLAN,inputs=inputs,sources={s:digest(Path(s)) for s in ("broad39.py","exit38.py","plan38.json","plan39.json")}),indent=2))


if __name__=="__main__":
    main()
