"""Use stop-aware historical payoffs in the calibration stage of account 31."""
import csv
import json
from pathlib import Path
import numpy as np

import adjust31
import audit33
from periodic27 import (ROOT, OUT as MODELS, STOP, STEP, HORIZONS, stamp, utc, digest,
                        lower_priority, atomic, save_csv)
from periodic27_data import targets

OUT = Path("reports/risk34")
PLAN = json.loads(Path("plan34.json").read_text())


def stopped_labels(t,marks,fills):
    """Keep the original outcome coverage. Never bridge missing time intervals."""
    if (len(t)<=max(HORIZONS) or np.any(np.diff(t)!=STEP) or
            fills.shape[:2]!=marks.shape or len(t)!=len(marks)
            or not np.isfinite(marks).all() or not np.isfinite(fills).all()):
        raise ValueError("Invalid panel")
    y = targets(fills)
    n = len(t)-max(HORIZONS)
    px = fills[:,:,0,0]
    if np.min(px)<=0 or np.min(marks)<=0:
        raise ValueError("Nonpositive price")
    active = fills[:,:,0,2]>0
    entry = px[:n]
    boundary = entry*(1-STOP)
    locked = np.zeros(entry.shape)
    revised = np.zeros(entry.shape)
    for k in range(1,max(HORIZONS)+1):
        bar = slice(k,k+n)
        hit = (locked==0)&(marks[bar]<=boundary)&active[bar]
        locked[hit] = px[bar][hit]
        if k in HORIZONS:
            revised += np.where(locked>0,locked,px[bar])/entry-1
    usable = np.isfinite(y[:n])
    y[:n] = np.where(usable,revised*10000/len(HORIZONS),np.nan)
    return y


def fit(prior):
    with np.load(ROOT/"history.npz",allow_pickle=False) as data, \
            np.load(MODELS/"predictions.npz",allow_pickle=False) as recorded:
        t,p = recorded["t"],recorded["scores"]
        rows = data["t"]>=stamp("2024-01-01")
        np.testing.assert_array_equal(t,data["t"][rows])
        m,f = data["marks"][rows],data["fills"][rows]
    labels = stopped_labels(t,m,f)
    original = targets(f)
    params,rows = {},[]
    for start,expected in prior.items():
        # Reproduce all 23 previous months as a check on the common sample.
        n,last,b,c = adjust31.coefficients(t,p,original,start)
        np.testing.assert_allclose([b,c],expected,atol=1e-10,rtol=0.)
        updated = adjust31.coefficients(t,p,labels,start)
        if updated[:2]!=(n,last):
            raise ValueError("Selection changed")
        params[start] = updated
        rows.append([utc(start)[:7],n,utc(last),b,c,*updated[-2:]])
    save_csv(OUT/"calibration.csv","month count last_utc old_common old_relative common relative",rows)
    return params


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    if PLAN["stop"]!=STOP or PLAN["scenarios"]!=list(adjust31.PLAN["scenarios"]):
        raise ValueError("Plan mismatch")
    weights,prior = audit33.verify()
    paths = json.loads((audit33.OUT/"inputs.json").read_text())
    if any(digest(Path(n))!=h for n,h in paths.items()):
        raise ValueError("Changed inputs")
    params = fit(prior)
    with (adjust31.OUT/"simulation.csv").open() as f:
        earlier = {(r["quote"],r["scenario"]):float(r["net"]) for r in csv.DictReader(f)
                   if r["policy"]=="adjusted"}
    summary,orders,checks = [],[],{}
    for q in (PLAN["primary"],PLAN["reference"]):
        t,x,m,f = adjust31.panel(q)
        raw = adjust31.predict(t,x,weights)
        with np.load(audit33.OUT/f"{q}.npz",allow_pickle=False) as ref:
            for name,v in (("t",t),("marks",m),("fills",f)):
                np.testing.assert_array_equal(v,ref[name])
            np.testing.assert_allclose(adjust31.adjust(t,raw,prior),ref["scores"],atol=1e-9,rtol=0.)
        p = adjust31.adjust(t,raw,params)
        for scenario in PLAN["scenarios"]:
            row,trades = adjust31.simulate(q,t,p,m,f,scenario,"adjusted")
            row["policy"] = "risk34"
            row["prior_net"] = earlier[q,scenario]
            row["delta"] = row["net"]-row["prior_net"]
            checks[q+"-"+scenario] = adjust31.passed(dict(net=row["prior_net"]),row)
            summary.append(row)
            orders.extend([[q,scenario,*r] for r in trades])
            print(q,scenario,*(row[k] for k in ("days","buys","net","net_2026","ex3","delta")),flush=True)
    save_csv(OUT/"simulation.csv"," ".join(summary[0]),[list(r.values()) for r in summary])
    save_csv(OUT/"exits.csv","quote scenario start_ms end_ms asset reason hours entry_px exit_px cost net share",orders)
    atomic(OUT/"result.json",json.dumps(dict(checks=checks,passed=all(checks.values()),
            plan=PLAN,inputs=paths,source=digest(Path(__file__))),indent=2))


if __name__=="__main__":
    main()
