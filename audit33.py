"""Reproduce the original decision stream before attributing forecast and exit errors."""
import csv
import json
import math
from pathlib import Path
import numpy as np

import adjust31
from adjust31 import ASSETS, MODELS, STEP, NAMES, digest, stamp, utc, targets, predict, panel, replay
from periodic27 import edge, costs, lower_priority
from report import save_csv, atomic
from windows33 import PLAN, OUT, START, END, SOURCE, ledger


def verify():
    meta = json.loads((adjust31.OUT/"result.json").read_text())
    ctrl = meta["control"]
    if (meta["plan"]!=adjust31.PLAN or meta["source"]!=digest(Path("adjust31.py"))
        or ctrl["history"]!=digest(adjust31.ROOT/"history.npz")
        or ctrl["usdc"]!=digest(adjust31.usdc28.ROOT/"manifest.json")
        or any(digest(Path(n))!=h for n,h in ctrl["sources"].items())):
        raise ValueError("Incompatible input")
    with (adjust31.OUT/"slopes.csv").open() as f:
        params = {stamp(r["month"]+"-01"):(float(r["common"]),float(r["relative"]))
                  for r in csv.DictReader(f)}
    return ctrl["models"],params


def describe(data):
    observed = [r for r in data if r["target_bp"] is not None]
    def avg(field):
        return float(np.mean([r[field] for r in observed])) if observed else None
    weighted = math.fsum(r["cost"] for r in observed)
    def bw(field):
        return math.fsum(r["cost"]*r[field] for r in observed)/weighted if weighted else None
    return [len(data),len(observed),avg("forecast_bp"),avg("target_bp"),avg("exit_bp"),
            bw("target_bp"),bw("exit_bp"),math.fsum(r["net"] for r in data),
            *[avg(f"h{h}_bp") for h in PLAN["horizons_hours"]]]


def audit(q,weights,params):
    t,x,m,f = panel(q)
    np.testing.assert_array_equal(t,np.arange(START,END,STEP,dtype=np.int64))
    raw = predict(t,x,weights)
    p = adjust31.adjust(t,raw,params)
    y = targets(f)
    buys,tx,curve,held,_,missed = replay(t,p,m,f)
    if held is not None:
        raise ValueError("Expected fully closed ledger")
    buy,sell = costs(PLAN["scenarios"]["normal"][1])
    data = []
    for r,b,tr in zip(ledger(q),buys,tx,strict=True):
        s,e,a,reason,hours,entry,exit_px,cost,net,share = tr
        if (s,e,a,reason)!=(int(r["start_ms"]),int(r["end_ms"]),r["asset"],r["reason"]):
            raise ValueError("Trade identity mismatch")
        np.testing.assert_allclose([hours,entry,exit_px,cost,net,share],
            [float(r[k]) for k in ("hours","entry_px","exit_px","cost","net","share")],atol=1e-8,rtol=0.)
        i,j = (s-START)//STEP,ASSETS.index(a)
        if b[:2]!=[s,a] or p[i,j]!=p[i].max() or b[4]<=edge():
            raise ValueError("Entry decision mismatch")
        marks = {}
        for h in PLAN["horizons_hours"]:
            k = i+h*4
            valid = k<len(t) and f[k,j,0,2]>0
            marks[f"h{h}_bp"] = 1e4*(f[k,j,0,0]/entry-1) if valid else None
        label = float(y[i,j]) if np.isfinite(y[i,j]) else None
        if label is not None and not math.isclose(np.mean(list(marks.values())),label,abs_tol=1e-8):
            raise ValueError("Target mismatch")
        close = 1e4*(exit_px/entry-1)
        if not math.isclose(cost*((1+close/1e4)*sell/buy-1),net,abs_tol=1e-8):
            raise ValueError("Cost mismatch")
        data.append(dict(quote=q,entry_utc=utc(s),exit_utc=utc(e),asset=a,reason=reason,
                         hours=hours,cost=cost,forecast_bp=p[i,j],target_bp=label,exit_bp=close,
                         net=net,**marks))
    np.savez_compressed(OUT/f"{q}.npz",t=t,scores=p,marks=m,fills=f)
    top = p.argmax(1)
    selected = p.max(1)>edge()
    chosen = np.isin(t,[b[0] for b in buys])
    if not selected[chosen].all():
        raise ValueError("Purchase below costs")
    subsets = []
    for name,use in (("entered",chosen),("not_entered",selected&~chosen),("all",selected)):
        obs = y[np.arange(len(t)),top]
        valid = use&np.isfinite(obs)
        subsets.append([q,name,int(use.sum()),int(valid.sum()),p.max(1)[valid].mean(),obs[valid].mean()])
    save_csv(OUT/f"{q}-entries.csv"," ".join(data[0]),[list(r.values()) for r in data])
    stats = [[q,"all",*describe(data)]]
    for field in ("reason","asset"):
        for value in sorted({r[field] for r in data}):
            stats.append([q,value,*describe([r for r in data if r[field]==value])])
    print(stats[0],subsets,flush=True)
    return stats,subsets


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    weights,params = verify()
    stats,subsets = [],[]
    for q in (PLAN["quote"],PLAN["reference"]):
        summary,groups = audit(q,weights,params)
        stats.extend(summary)
        subsets.extend(groups)
    save_csv(OUT/"summary.csv","quote group entries complete forecast_bp target_bp exit_bp weighted_target_bp weighted_exit_bp net h1_bp h4_bp h12_bp h24_bp",stats)
    save_csv(OUT/"selection.csv","quote group count complete forecast_bp target_bp",subsets)
    paths = [SOURCE,Path("audit33.py"),Path("windows33.py"),Path("plan33.json"),
             adjust31.OUT/"slopes.csv",adjust31.OUT/"result.json",OUT/"USDC.npz",OUT/"USDT.npz"]
    atomic(OUT/"inputs.json",json.dumps({str(p):digest(p) for p in paths},indent=2))


if __name__=="__main__":
    main()
