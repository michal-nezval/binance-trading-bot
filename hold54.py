"""Reproduce the first evaluation, then score new November days separately."""
import csv
import json
import numpy as np
from review54 import aligned,read,metric,ungrouped,check,BASE,TEST_START
from depth54 import ASSETS,OUT,CACHE,STEP,digest,utc,save_csv,atomic


def main():
    first = OUT/"first19"
    original = json.loads((first/"model.json").read_text())
    old = json.loads((first/"manifest.json").read_text())
    latest = json.loads((CACHE/"manifest.json").read_text())
    check(original["data"]==digest(first/"manifest.json"),"Changed first snapshot")
    check(original["control"]==digest(BASE/"scores.npz"),"Changed baseline")
    check(old["days"]==latest["days"][:19] and old["days"][-1]=="2026-11-19","Changed calendar")
    check(old["files"].items()<=latest["files"].items(),"Changed first 19 days")
    model = json.loads((OUT/"model.json").read_text())
    check(model["data"]==digest(CACHE/"manifest.json"),"Stale model")
    check(all(original[k]==model[k] for k in original if k!="data"),"Changed model")
    t,x,status = read()
    c,_,atr,rank,signals = aligned(t)
    sd = np.array(original["sd"])
    z = np.clip((x-original["mean"])/np.where(sd>1e-10,sd,1.),-5,5)
    scores = dict(original=rank,book=z@original["book"],combined=rank+z@original["add"])
    def clock(a):
        return utc(int(t[a[0]])+int(a[1])*STEP)
    def compare(period):
        labels = np.where((status=="ok")&period[:,None,None],c,1)
        return [[ASSETS[a[2]],clock(a),clock(b),*[p[a]-p[b] for p in scores.values()]]
                for a,b in ungrouped(labels,atr,t)]
    initial = compare((t>=TEST_START)&(t<=t[18]))
    with (first/"matches.csv").open(encoding="utf-8-sig",newline="") as f:
        retained = [row[1:4]+row[-3:] for row in csv.reader(f) if row[0]=="test"]
    check([r[:3] for r in retained]==[r[:3] for r in initial],"First pairs changed")
    def delta(rows):
        return np.array([r[3:] for r in rows],dtype=float).reshape(-1,3)
    np.testing.assert_allclose(delta(initial),delta(retained),atol=1e-12,rtol=0.)
    fresh = compare(t>t[18])
    save_csv(OUT/"new_matches.csv","asset win adverse original_diff book_diff combined_diff",fresh)
    summary = {"new_days":latest["days"][19:],"signals":[]}
    for label,rows in [("initial",initial),("new_only",fresh),("pooled_fixed",initial+fresh)]:
        summary[label] = {k:metric(col) for k,col in zip(scores,delta(rows).T)}
    for key in zip(*np.where((t>=TEST_START)[:,None,None]&(status=="ok")&(signals>0))):
        summary["signals"].append([clock(key),ASSETS[key[2]],*[float(p[key]) for p in scores.values()]])
    atomic(OUT/"frozen.json",json.dumps(summary,indent=2))
    print(summary)


if __name__=="__main__":
    main()
