"""Out-of-sample inventory risk and account-level impact of the two components."""
import json
import numpy as np
from settle59 import (BASE,RAW,OUT,ASSETS,FIELDS,DATES,DAY,sources,labels,verify,stamp,check,digest,
                      save_csv,atomic,predict_risk,utc)
from replay40 import replay
from verify40 import read,main as audit
from attribution44 import intervals,evaluate


def metrics(p,r):
    p = np.clip(p,1e-15,1.-1e-15)
    if p.shape!=r.shape or not np.isfinite(p).all():
        raise ValueError("Invalid risk observations")
    brier = (p-r)**2
    cross = -np.where(r,np.log(p),np.log1p(-p))
    k = int(np.ceil(.01*p.size))
    threshold = np.partition(p.ravel(),-k)[-k]
    above,tied = p>threshold,p==threshold
    # Fractional credit at the cutoff avoids arbitrary ordering of tied timestamps.
    hits = float(r[above].sum()+(k-above.sum())*r[tied].mean())
    return [p.size,int(r.sum()),p.sum(),brier.mean(),cross.mean(),k,hits]


def candidates(s):
    return (s>0)&(np.arange(len(ASSETS))==s.argmax(2)[...,None])


def report_risk():
    t,x,y,r = labels(verify())
    use = t>=DATES[0]
    np.testing.assert_array_equal(t[use],DATES)
    x,y,r = x[use],y[use],r[use]
    meta = json.loads((OUT/"training.json").read_text())
    check(meta["risk"]==digest(OUT/"risk.json"),"Changed coefficients")
    models = json.loads((OUT/"risk.json").read_text())
    with np.load(OUT/"scores.npz",allow_pickle=False) as data:
        p = {k:data[k] for k in ("base","clock","risk")}
        severity,priced = data["severity"],data["USDC"]
        np.testing.assert_array_equal(DATES,data["t"])
    with np.load(RAW/"scores.npz",allow_pickle=False) as data:
        plain = data["USDC"]
    with np.load(BASE/"scores.npz",allow_pickle=False) as data:
        control = data["USDC"]
    np.testing.assert_allclose(plain+p["risk"]*(severity-plain),priced,rtol=0.,atol=1e-10)
    months = np.array([utc(int(day))[:7] for day in DATES])
    for m in set(months):
        ix = months==m
        model = models[m]
        np.testing.assert_array_equal(severity[ix],model["severity"])
        check(digest(OUT/f"value-{m}.txt")==model["sha"],"Changed model")
        for key,method in (("clock","clock"),("risk","full")):
            pred = predict_risk(x[ix].reshape(-1,len(FIELDS)),model[method])
            np.testing.assert_allclose(pred,p[key][ix].ravel(),rtol=1e-10,atol=1e-12)
    sections = [("all",DATES>=DATES[0]),("2025",DATES<stamp("2026-01-01")),("2026",DATES>=stamp("2026-01-01"))]
    rows = [[section,key,*metrics(q[mask],r[mask])] for section,mask in sections for key,q in p.items()]
    save_csv(OUT/"risk.csv","period method n events expected brier log_loss top_n captured",rows)
    print(rows[:3],flush=True)
    stats = []
    orig,clean,adjusted = map(candidates,(control,plain,priced))
    for name,mask in (("control40",orig),("unpriced",clean),("priced",adjusted),
                      ("removed",clean&~adjusted),("added",adjusted&~clean)):
        stats.append([name,int(mask.sum()),int(mask.any((1,2)).sum()),int(r[mask].sum()),p["risk"][mask].sum(),
                      *[v[mask].mean() if mask.any() else None for v in (plain,priced,y)]])
    save_csv(OUT/"proposals.csv","sample signals days residual expected_residual value_bp priced_bp realized_bp",stats)
    print(stats,flush=True)


def normal(folder,filename):
    return [r for r in read(filename,folder) if r["quote"]=="USDC" and r["scenario"]=="normal"]


def daily(folder):
    ledger = normal(folder,"days.csv")
    np.testing.assert_array_equal([stamp(r["day"]) for r in ledger],DATES)
    net = np.array([float(r["net"]) for r in ledger])
    row, = normal(folder,"simulation.csv")
    check(abs(net.sum()-float(row["net"]))<1e-7,"Ledger mismatch")
    return net


def effect(delta):
    _,bounds,n = intervals(np.column_stack((np.ones(len(delta)),delta)))
    return [float(delta.sum()),*(bounds[:,0]*len(delta)).tolist(),n]


def main():
    report_risk()
    benchmark, = normal(BASE,"simulation.csv")
    for path in (RAW,OUT):
        replay(path,sources(),benchmark=benchmark)
        audit(path)
    evaluate((("40",BASE),("clean",RAW),("59",OUT)),OUT/"attribution")
    original,plain,priced = map(daily,(BASE,RAW,OUT))
    comparison = {"clean_vs_40":effect(plain-original),"priced_vs_40":effect(priced-original),
                  "priced_vs_clean":effect(priced-plain)}
    comparison["passed"] = bool(json.loads((OUT/"result.json").read_text())["passed"]
                                and comparison["priced_vs_40"][1]>0)
    atomic(OUT/"comparison.json",json.dumps(comparison,indent=2))
    print(comparison)


if __name__=="__main__":
    main()
