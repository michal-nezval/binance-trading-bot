"""Verify the selection-stage experiment on common opportunities and simulated ledgers."""
import json
import numpy as np
from select56 import OUT,BASE,ASSETS,DATES,LEFT,corpus,sources,check,save_csv,atomic,decide,folds
from funnel55 import forecasts,trades
from replay40 import replay
from verify40 import read,main as audit
from attribution44 import intervals,evaluate
from market import stamp


def normal(folder,filename):
    return [r for r in read(filename,folder) if r["quote"]=="USDC" and r["scenario"]=="normal"]


def best(scores):
    return (scores>0)&(np.arange(len(ASSETS))==scores.argmax(2)[...,None])


def main():
    benchmark, = normal(BASE,"simulation.csv")
    replay(OUT,sources(),benchmark=benchmark)
    audit(OUT)
    evaluate((("56",OUT),),OUT/"attribution")
    a,b = map(forecasts,(BASE,OUT))
    with corpus() as data:
        use = data["t"]>=LEFT
        np.testing.assert_array_equal(data["t"][use],DATES)
        c,y = data["classes"][use],data["y"][use]
    with np.load(OUT/"scores.npz",allow_pickle=False) as data:
        prob = data["prob"]
    reference = {r["first_month"]:r for r in read("models.csv",BASE)}
    for m,start,stop in folds():
        ix = (DATES>=start)&(DATES<stop)
        means = np.array([float(reference[m][k]) for k in ("mean_loss","mean_other","mean_win")])
        np.testing.assert_allclose(decide(prob[ix],means),b[ix],atol=1e-10,rtol=0.)
    rows = []
    old,new = best(a),best(b)
    for name,mask in [("51",old),("56",new),("both",old&new),("only51",old&~new),("only56",new&~old)]:
        rows.append([name,int(mask.sum()),*np.bincount(c[mask],minlength=3),
                     float(y[mask].mean()) if mask.any() else None])
    save_csv(OUT/"candidates.csv","model candidates adverse other large_wins mean_bp",rows)
    def daily(folder):
        events = normal(folder,"days.csv")
        np.testing.assert_array_equal([stamp(r["day"]) for r in events],DATES)
        return np.array([float(r["net"]) for r in events])
    delta = daily(OUT)-daily(BASE)
    _,bounds,n = intervals(np.column_stack((np.ones(len(DATES)),delta)))
    improved, = normal(OUT,"simulation.csv")
    check(abs(delta.sum()-float(improved["net"])+float(benchmark["net"]))<1e-7,"Ledger mismatch")
    summary = dict(passed=json.loads((OUT/"result.json").read_text())["passed"],
                   shared_entries=len(trades(OUT).keys()&trades(BASE).keys()),delta=float(delta.sum()),
                   interval=(bounds[:,0]*len(DATES)).tolist(),draws=n)
    atomic(OUT/"comparison.json",json.dumps(summary,indent=2))
    print(rows,summary)


if __name__=="__main__":
    main()
