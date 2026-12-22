"""Recheck exported paths, marginal latency coverage and contributions."""
import csv
import json
from collections import defaultdict
import numpy as np
import score147 as z
from score147 import LOAD,ROOT,e,m,LAGS


def rows(name):
    with (ROOT/name).open(newline="") as src:
        return list(csv.DictReader(src))


def run():
    report=LOAD(ROOT/"result.json")
    m.check(report["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in report["files"].items()),"Bad results")
    clocks=defaultdict(dict)
    for r in rows("clocks.csv"):
        clocks[r["day"]][int(r["trial"])]=(int(r["buy"]),int(r["sell"]))
    m.check(len(clocks)==55,"Missing calendar")
    for d,grid in clocks.items():
        m.check(set(grid)==set(range(len(LAGS))) and all(tuple(sorted(v))==LAGS for v in zip(*grid.values())),
                "Unbalanced clock")
    daily=defaultdict(dict)
    for r in rows("days.csv"):
        k=r["mode"],r["costs"],r["arm"],r["window"]
        m.check(r["day"] in clocks and r["day"] not in daily[k],"Bad contribution")
        daily[k][r["day"]]=float(r["mean"])
    groups=defaultdict(list)
    for r in rows("paths.csv"):
        groups[r["mode"],r["costs"],r["arm"],r["window"]].append(r)
    m.check(len(groups)==48 and report["paths"]==len(groups)*121,"Bad account count")
    result={}
    for (mode,sc,arm,w),values in groups.items():
        m.check([int(v["trial"]) for v in values]==list(range(len(LAGS))),"Missing path")
        block=report["groups"][mode][sc][arm][w]
        for col,k in (("net","net"),("ex3","ex3"),("dd","drawdown"),("stops","risk")):
            x=sorted(float(v[col]) for v in values)
            e.match(block[k]["p05"],x[6])
            e.match(block[k]["p95"],x[114])
            e.match(block[k]["median"],x[60])
            e.match(block[k]["mean"],sum(x)/len(x))
        m.check(block["halts"]==sum(bool(v["halt"] or v["halt_ex3"]) for v in values),"Bad halt count")
        subset=daily[mode,sc,arm,w]
        m.check(set(subset).issubset(e.prior.WINDOWS[w]),"Day outside sample")
        m.check(len(subset)==dict(combined=55,prints=20,old_usdc=35)[w],"Wrong day count")
        e.match(sum(subset.values()),block["net"]["mean"])
        if w=="prints" and arm=="model":
            low=min(subset,key=subset.get)
            high=max(subset,key=subset.get)
            result[mode+"_"+sc]=dict(worst=low,worst_mean=subset[low],best=high,best_mean=subset[high],
                  mean_without_oct10=sum(subset.values())-subset[e.r.OUTLIER],
                  fixed_three_winners_removed=sum(sorted(subset.values())[:-3]))
    doc=dict(code=m.digest(m.BASE/"audit147.py"),source=m.digest(ROOT/"result.json"),verified=len(groups)*121,
             recent=result)
    m.atomic(ROOT/"audit.json",json.dumps(doc,indent=2,allow_nan=False))
    print(doc["verified"],result["paired_normal"],result["paired_thin"])


if __name__=="__main__":
    run()
