"""Vary only the evaluation matches. Coefficients and all predictions stay fixed."""
from pathlib import Path
import csv
import json
import numpy as np
from review54 import aligned,read,metric,TEST_START
from depth54 import ASSETS,OUT,CACHE,STEP,digest,utc,save_csv,atomic
from panel43 import OUT as SAMPLE


def match(c,atr,eligible,seed):
    rng = np.random.default_rng(seed)
    wins,loss = [],[]
    for a in range(len(ASSETS)):
        d,i = np.where((c[:,:,a]==0)&eligible[:,:,a])
        available = np.ones(len(d),dtype=bool)
        for b,j in rng.permutation(np.argwhere((c[:,:,a]==2)&eligible[:,:,a])):
            if atr[b,j,a]<=0:
                continue
            gap = np.abs(atr[d,i,a]/atr[b,j,a]-1.)
            ids = np.flatnonzero(available & (d!=b) & (gap<=.10))
            if not len(ids):
                continue
            k = rng.choice(ids)
            available[k]=False
            wins.append((b,j,a))
            loss.append((d[k],i[k],a))
    return tuple(np.asarray(wins).T),tuple(np.asarray(loss).T)


def verify_overlap(t,x,valid):
    ref = json.loads((SAMPLE/"summary.json").read_text())
    if digest(SAMPLE/"features.csv")!=ref["features"]:
        raise ValueError("Reference changed")
    checked = 0
    with (SAMPLE/"features.csv").open(encoding="utf-8-sig",newline="") as file:
        for r in csv.DictReader(file):
            ts = int(r["t"])
            d,i = divmod((ts-int(t[0]))//STEP,96)
            a = ASSETS.index(r["asset"])
            if d<0 or d>=len(t) or i>=valid.shape[1] or not valid[d,i,a] or not r["imbalance_change"]:
                continue
            if t[d]+i*STEP!=ts:
                raise ValueError("Reference clock mismatch")
            expected = [float(r["spread_bp"]),np.log1p(float(r["bid10"])+float(r["ask10"])),
                        *[float(r[k]) for k in ("imbalance","spread_change_bp","imbalance_change","return30_bp")]]
            np.testing.assert_allclose(x[d,i,a,[0,1,2,3,5,6]],expected,rtol=1e-10,atol=1e-9)
            checked+=1
    return checked


def main():
    model = json.loads((OUT/"model.json").read_text())
    if model["data"]!=digest(CACHE/"manifest.json"):
        raise ValueError("Stale model")
    t,x,status = read()
    c,_,atr,rank,_ = aligned(t)
    sd = np.array(model["sd"])
    z = np.clip((x-model["mean"])/np.where(sd>1e-10,sd,1.),-5,5)
    forecasts = [rank,z@model["book"],rank+z@model["add"]]
    valid = status=="ok"
    overlap = verify_overlap(t,x,valid)
    test = valid & (t>=TEST_START)[:,None,None]
    results = []
    def run(label,seed,eligible):
        w,l = match(c,atr,eligible,seed)
        metrics = [metric(p[w]-p[l]) for p in forecasts]
        results.append([label,seed,len(w[0]),*[m[1] for m in metrics],*[m[2] for m in metrics]])
    for seed in range(100):
        run("all",seed,test)
    for d in t[t>=TEST_START]:
        run(utc(int(d))[:10],0,test & (t!=d)[:,None,None])
    save_csv(OUT/"sensitivity.csv","excluded_day seed pairs original book combined original_loss book_loss combined_loss",results)
    summary = {"overlap":overlap}
    for key,rows in (("alternative_pairs",results[:100]),("remove_day",results[100:])):
        a = np.array([r[2:] for r in rows])
        summary[key] = dict(count=len(a),avg=a.mean(0).tolist(),
            combo_wins=int((a[:,3]>a[:,1]).sum()),loss_improved=int((a[:,6]<a[:,4]).sum()),
            delta_range=[float(f(a[:,3]-a[:,1])) for f in (min,max)])
    atomic(OUT/"sensitivity.json",json.dumps(summary,indent=2))
    print(summary)


if __name__=="__main__":
    main()
