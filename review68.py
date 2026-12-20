"""Verify past-only thresholds, count extreme observations, and reconcile both accounts."""
import json
import numpy as np
from tails68 import (OUT,BASE,DATES,LEFT,corpus,sources,check,save_csv,atomic,decide,
                     folds,labels,values,SPEC)
from review51 import top
from review56 import normal,best
from replay40 import replay
from verify40 import read,main as audit
from attribution44 import intervals
from market import stamp
from winners51 import DAY


def review(OUT=OUT,BASE=BASE,control="51",experiment="68",sources=sources):
    benchmark, = normal(BASE,"simulation.csv")
    replay(OUT,sources(),benchmark=benchmark)
    audit(OUT)
    with corpus() as data:
        t,y,residual = (data[k] for k in ("t","y","residual"))
    np.testing.assert_array_equal(t[t>=LEFT],DATES)
    actual = y[t>=LEFT]
    target = np.full(actual.shape,255,dtype=np.uint8)
    selected = {}
    models = read("models.csv",OUT)
    for model,folder in ((control,BASE),(experiment,OUT)):
        with np.load(folder/"scores.npz",allow_pickle=False) as data:
            np.testing.assert_array_equal(data["t"],DATES)
            prob,scores = data["prob"],data["USDC"]
        high = np.zeros_like(scores,dtype=bool)
        for (m,start,stop),record in zip(folds(),models,strict=True):
            use = (DATES>=start)&(DATES<stop)
            high[use] = top(prob[use,...,2],np.ones_like(scores[use],dtype=bool))
            if model==experiment:
                fit = t<start-DAY
                cut = float(record["cut_bp"])
                check(m==record["first_month"] and stamp(record["last_training_day"])==t[fit][-1],"Bad dates")
                np.testing.assert_allclose(cut,np.percentile(y[fit],SPEC["quantile"]*100))
                means = values(labels(y[fit],residual[fit],cut),y[fit])
                np.testing.assert_allclose(scores[use],decide(prob[use],means),atol=1e-10)
                target[use] = labels(actual[use],residual[t>=LEFT][use],cut)
        selected[model+"-top"] = high
        selected[model+"-policy"] = best(scores)
    check(target.max()<=2,"Unscored months")
    rows = []
    for group,mask in [("all",target<=2),*selected.items()]:
        for period,days in (("all",DATES>=LEFT),("2025",DATES<stamp("2026-01-01")),("2026",DATES>=stamp("2026-01-01"))):
            use = mask & days[:,None,None]
            row = [group,period,int(use.sum()),int(use.any((1,2)).sum()),*np.bincount(target[use],minlength=3),
                   actual[use].mean() if use.any() else None]
            rows.append(row)
            if period=="all":
                print(*row)
    save_csv(OUT/"recognition.csv","group period examples days losses other wins mean_net_bp",rows)
    def daily(folder):
        events = normal(folder,"days.csv")
        np.testing.assert_array_equal([stamp(r["day"]) for r in events],DATES)
        return np.array([float(r["net"]) for r in events])
    net = daily(OUT)
    delta = net-daily(BASE)
    _,bounds,n = intervals(np.column_stack((np.ones(len(DATES)),net,delta)))
    summary = dict(passed=json.loads((OUT/"result.json").read_text())["passed"],
                   net=float(net.sum()),delta=float(delta.sum()),draws=n,
                   net_interval=(bounds[:,0]*len(DATES)).tolist(),delta_interval=(bounds[:,1]*len(DATES)).tolist())
    atomic(OUT/"comparison.json",json.dumps(summary,indent=2))
    print(summary)


if __name__=="__main__":
    review()
