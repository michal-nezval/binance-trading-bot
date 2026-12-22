"""Descriptive decomposition at equal aggregate turnover. Never supplies trading decisions."""
import json
import numpy as np
from score136 import ROOT,m,a,e,c,RULES,inputs,checked,BUDGET,version


def match_volume(jobs,target,rule):
    # Entry demand is capped by the preceding rule's participation budget in each one-minute slice.
    gross=(1+e.FEE)*(1+rule.slip)
    spent=[]
    for book,key in jobs:
        at=key[1]+rule.sale
        fill=book.buy.take(at,at+1,BUDGET/gross,rule.share)
        spent.append(min(BUDGET,float(fill.used)*gross))
    m.check(0<target<=sum(spent)+1e-7,"Invalid volume")
    lo,hi=0.,float(BUDGET)
    for i in range(60):
        size=(lo+hi)/2
        if sum(min(size,v) for v in spent)<target:
            lo=size
        else:
            hi=size
    return hi


def scenario(jobs,sc,x,models,arrays):
    rule=RULES[sc]
    def run(arm,cap):
        amounts=[]
        for book,key in jobs:
            tx=checked(book,cap,rule,arm,key,x,models,arrays[key[0],rule.sale])
            amounts.append((tx.paid,tx.net) if tx else (0.,0.))
        return np.array(amounts)
    limited=run("cap",BUDGET)
    normal=run("regular",BUDGET)
    size=match_volume(jobs,limited[:,0].sum(),rule)
    matched=run("regular",size)
    m.check(abs(matched[:,0].sum()-limited[:,0].sum())<1e-7,"Volume mismatch")
    delta=limited[:,1]-matched[:,1]
    result=dict(budget=size,paid=float(limited[:,0].sum()),limited=float(limited[:,1].sum()),
          normal=float(normal[:,1].sum()),matched=float(matched[:,1].sum()),
          volume=float((matched[:,1]-normal[:,1]).sum()),other=float(delta.sum()),
          skipped=float(delta[limited[:,0]==0].sum()),kept=float(delta[limited[:,0]>0].sum()))
    return result


def run():
    path=ROOT/"result.json"
    info=a.ready94.load(path)
    m.check(info["code"]==version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad results")
    blocks,books,x,models,arrays=inputs()
    groups={}
    for w,days in blocks.items():
        jobs=[books[d] for d in days if d in books]
        groups[w]={}
        for sc in RULES:
            res=scenario(jobs,sc,x,models,arrays)
            ref=info["groups"][w][sc]["attr"]["cap"]
            m.check(abs(res["limited"]-res["normal"]-sum(r["delta"] for r in ref.values()))<1e-7,
                    "Fixed-size attribution mismatch")
            groups[w][sc]=res
            print(w,sc,[round(v,2) for v in res.values()])
    m.atomic(ROOT/"volume.json",json.dumps(dict(groups=groups,source=m.digest(path),code=m.digest(m.BASE/"volume136.py")),
                                         indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
