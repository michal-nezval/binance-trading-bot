"""Use non-overlapping, fixed November batches to keep evaluation pair membership stable."""
import json
import numpy as np
from review54 import aligned,read,metric,ungrouped,check,BASE,TEST_START
from depth54 import ASSETS,OUT,CACHE,STEP,digest,utc,save_csv,atomic,stamp


def main():
    latest = json.loads((CACHE/"manifest.json").read_text())
    model = json.loads((OUT/"model.json").read_text())
    check(model["data"]==digest(CACHE/"manifest.json"),"Stale model")
    check(model["control"]==digest(BASE/"scores.npz"),"Changed baseline")
    for n in (19,21):
        first = OUT/f"first{n}"
        old = json.loads((first/"manifest.json").read_text())
        original = json.loads((first/"model.json").read_text())
        check(original["data"]==digest(first/"manifest.json"),"Invalid snapshot")
        check(old["days"]==latest["days"][:n] and old["files"].items()<=latest["files"].items(),"Changed inputs")
        check(all(original[k]==model[k] for k in original if k!="data"),"Changed model")
    t,x,status = read()
    c,_,atr,rank,_ = aligned(t)
    sd = np.array(model["sd"])
    z = np.clip((x-model["mean"])/np.where(sd>1e-10,sd,1.),-5,5)
    forecasts = dict(original=rank,book=z@model["book"],combined=rank+z@model["add"])
    clock = lambda k: utc(int(t[k[0]])+int(k[1])*STEP)
    rows,summary = [],{}
    def report(sample):
        differences = np.array([r[-3:] for r in sample]).reshape(-1,3)
        return {key:metric(col) for key,col in zip(forecasts,differences.T)}
    for start,end in ((9,19),(20,21),(22,24),(25,27),(28,30)):
        days = [stamp(f"2026-11-{d:02d}") for d in range(start,end+1)]
        if not np.isin(days,t).all():
            continue
        mask = np.isin(t,days)[:,None,None]&(status=="ok")
        labels = np.where(mask,c,1)
        batch = f"Nov{start}_{end}"
        sample = [[batch,ASSETS[a[2]],clock(a),clock(b),*[p[a]-p[b] for p in forecasts.values()]]
                  for a,b in ungrouped(labels,atr,t)]
        summary[batch] = report(sample)
        rows.extend(sample)
    prior = json.loads((OUT/"first21"/"frozen.json").read_text())
    for batch,name in (("Nov9_19","initial"),("Nov20_21","new_only")):
        for key in forecasts:
            np.testing.assert_allclose(summary[batch][key],prior[name][key],atol=1e-12,rtol=0.)
    summary["pooled"] = report(rows)
    save_csv(OUT/"blocks.csv","batch asset win adverse original_diff book_diff combined_diff",rows)
    atomic(OUT/"blocks.json",json.dumps(summary,indent=2))
    print(summary)


if __name__=="__main__":
    main()
