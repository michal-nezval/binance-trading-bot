"""Recheck purged fits, every prediction and matched choices; quantify timing headroom."""
from collections import Counter,defaultdict
from datetime import date
import csv
import json
import math
import numpy as np
import score150 as z
from score150 import ROOT,m,LOAD,u,c,DAYS,e,CAP,s


def audit_fit():
    items=u.corpus()
    preds,stats=z.read()
    fitted=LOAD(ROOT/"fit.json")["fits"]
    predicted=set()
    for i,origin in enumerate(DAYS[::28]):
        model=fitted[origin]
        train=[r for r in items if (date.fromisoformat(origin)-date.fromisoformat(r["day"])).days>=2]
        test=[r for r in items if r["day"] in DAYS[i*28:i*28+28]]
        counts=Counter(r["day"] for r in train)
        m.check(model["last"]==max(counts) and (len(train),len(counts),len(test))==
                (model["n"],model["days"],model["n_test"]),"Fold mismatch")
        weights=np.array([1/counts[r["day"]] for r in train])
        for method in u.METHODS:
            names=c.NAMES if method=="flow" else c.tr.NAMES
            x=np.array([[float(r[k]) for k in names] for r in train])
            prefix="proxy_" if method=="approx" else ""
            def label(row):
                return (float(row[prefix+"early"])-float(row[prefix+"wait"]))/float(row["drop"])/CAP
            y=np.array([label(r) for r in train])
            for output in ("delta","prob"):
                coeff=c.tr.model.solve(x,y if output=="delta" else y>0,weights,output=="prob")
                for k in ("coef","mean","sd"):
                    np.testing.assert_allclose(coeff[k],model[method][output][k],atol=1e-10,rtol=0)
                for r in test:
                    key=(r["day"],int(r["minute"]),r["asset"])
                    rec=preds[key]
                    m.check(rec["origin"]==origin,"Wrong forecast period")
                    if method=="exact":
                        e.match(float(rec["target"]),label(r))
                    if method=="approx":
                        e.match(float(rec["proxy"]),label(r))
                    score=coeff["coef"][0]+sum(b*(float(r[k])-mu)/sd for b,k,mu,sd in
                        zip(coeff["coef"][1:],names,coeff["mean"],coeff["sd"],strict=True))
                    expected=score if output=="delta" else 1/(1+math.exp(-score))
                    e.match(expected,float(rec[method if output=="delta" else method+"_p"]))
                    predicted.add(key)
            if method=="exact":
                e.match(model["frequency"],float(np.average(y>0,weights=weights)))
                for r in test:
                    e.match(float(preds[r["day"],int(r["minute"]),r["asset"]]["base"]),model["frequency"])
    m.check(len(fitted)==20 and set(preds)==predicted,"Missing forecast")
    return preds


def verify_orders(preds,res):
    records=u.read("orders.csv")
    choices={(r["level"],r["day"]):r for r in u.read("choices.csv")}
    m.check(len(choices)==79,"Missing choice")
    groups=defaultdict(list)
    for r in records:
        level,d,arm=r["level"],r["day"],r["arm"]
        p=preds[d,int(r["minute"]),r["asset"]]
        selection=choices[level,d]
        m.check(selection["origin"]==p["origin"] and selection["asset"]==p["asset"]
                and selection["minute"]==p["minute"],"Proposal changed")
        if arm in u.METHODS:
            choice="early" if float(p[arm])>0 else "standard"
            m.check(selection[arm]==choice,"Wrong selection")
        else:
            choice=arm
        m.check(choice==r["clock"] and (int(r["filled"]) or float(r["net"])==0.),"Execution mismatch")
        groups[level,r["cost"],r["seller"],arm].append(r)
    m.check(len(groups)==40,"Account count")
    for (level,sc,name,arm),orders in groups.items():
        stats=res["groups"][level][sc][name]["arms"][arm]["full"]
        cash=10000.
        prev=""
        for row in orders:
            m.check(prev<row["day"],"Overlapping days")
            e.match(float(row["budget"]),min(500.,cash*.05))
            cash+=float(row["net"])
            prev=row["day"]
        e.match(cash-10000,stats["net"])
        m.check(len(orders)==stats["submitted"] and sum(int(r["filled"]) for r in orders)==stats["filled"],
                "Count mismatch")
    return len(records)


def hindsight():
    # Fixed independent tickets only. Never feed ex-post choices into predictions.
    info=LOAD(s.ROOT/"result.json")
    path=s.ROOT/"comparisons.csv"
    m.check(info["files"][path.name]==m.digest(path),"Changed paired controls")
    with path.open(newline="") as src:
        pairs=[r for r in csv.DictReader(src) if r["day"] in DAYS and r["level"]=="broad3"]
    m.check(len(pairs)==20 and len(set(r["day"] for r in pairs))==20,"Missing opportunities")
    net=np.array([[float(r[k] or 0.) for k in ("early","wait")] for r in pairs])
    best=net.max(1)
    return dict(early=float(net[:,0].sum()),wait=float(net[:,1].sum()),perfect=float(best.sum()),
                better_early=int((net[:,0]>net[:,1]).sum()),including_skip=float(np.maximum(best,0).sum()))


def run():
    res=LOAD(ROOT/"result.json")
    m.check(res["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in res["files"].items()),"Input drift")
    preds=audit_fit()
    n=verify_orders(preds,res)
    info=dict(code=m.digest(m.BASE/"audit150.py"),source=m.digest(ROOT/"result.json"),
              audited=len(preds),orders=n,hindsight=hindsight())
    m.atomic(ROOT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    m.lower_priority()
    run()
