"""Decompose the descriptive 60% result. Reconstruct the one-position clock independently."""
import csv
import json
import numpy as np
import score117 as z
from score117 import ROOT,CALENDAR,ARMS,m,d,a,o,u,s,K


def compress(mask,p):
    m.check(mask.shape==p.shape and mask.ndim==3,"Shape mismatch")
    best=np.where(mask,p,-1.).argmax(-1)
    return mask&(np.arange(mask.shape[-1])==best[...,None])


def summarize(mask,p,price,net):
    i,j,k=np.nonzero(mask)
    count=np.bincount(i,minlength=len(net))
    idx=i,j,k
    clear=price[idx]>u.BARRIER
    n=len(i)
    if not n:
        return dict(n=0)
    return dict(n=n,days=int((count>0).sum()),peak=CALENDAR[count.argmax()],peak_count=int(count.max()),
                predicted=float(p[idx].mean()),cleared=int(clear.sum()),rate=float(clear.mean()),
                wins=int((net[idx]>0).sum()),mean=float(net[idx].mean()))


def equal_clock(eligible,leader,price,net):
    """Keep clock weights fixed when comparing a leader against eligible alternatives."""
    i,j=np.nonzero(eligible.any(-1))
    selected=eligible[i,j]
    n=selected.sum(-1)
    k=leader[i,j].argmax(-1)
    def row(mask):
        if not mask.any():
            return dict(clocks=0)
        def summarize(values):
            per_clock=(values[i,j]*selected).sum(-1)/n
            return dict(uniform=float(per_clock[mask].mean()),best=float(values[i,j,k][mask].mean()))
        return dict(clocks=int(mask.sum()),days=len(np.unique(i[mask])),
                    cleared=summarize(price>u.BARRIER),net=summarize(net))
    return dict(all=row(n>=1),single=row(n==1),multiple=row(n>=2),half_or_more=row(n>=d.W//2))


def run():
    report=a.ready94.load(ROOT/"result.json")
    for folder,files in ((m.BASE,report["code"]),(ROOT,report["files"])):
        m.check(all(m.digest(folder/k)==v for k,v in files.items()),"Changed evidence")
    x,y,net,limits=z.inputs()
    p=x[...,3]
    price=y[...,0]
    with (ROOT/"orders.csv").open(newline="") as src:
        rows=[row for row in csv.DictReader(src) if row["scenario"]=="normal" and row["sample"]=="all"]
    files=s.sim.tape.manifest()
    result={}
    for arm in ARMS:
        eligible=p>=.60 if arm=="absolute60" else p>limits[:,1,None,None]
        leader=compress(eligible,p)
        chosen=np.zeros_like(leader)
        actual=iter([row for row in rows if row["arm"]==arm])
        for sl in s.PERIODS.values():
            cash=s.sim.q.INITIAL
            for i in range(sl.start,sl.stop):
                day=CALENDAR[i]
                locked=-1
                for j,k in zip(*np.nonzero(leader[i]),strict=True):
                    minute=int(j)*o.f.STEP
                    if minute<=locked:
                        continue
                    asset=m.ASSETS[k]
                    row=next(actual)
                    m.check((day,minute,asset)==(row["day"],int(row["minute"]),row["asset"]),"Different order")
                    cap=min(s.TICKET,cash*o.f.PLAN["limit"])
                    s.check108.match(row["cap"],cap)
                    book=s.sim.tape.read(day,asset,files)
                    tx=s.sim.q.order(book,int(j),cap,"normal",s.sim.hold,diagnostics=False)
                    s.check108.match(row["net"],tx.net if tx else 0.)
                    chosen[i,j,k]=True
                    if tx:
                        locked=tx.last
                        cash+=tx.net
        m.check(next(actual,None) is None,"Unmatched decisions")
        masks=dict(all_pairs=eligible,one_per_clock=leader,while_occupied=leader&~chosen,flat=chosen)
        result[arm]={key:summarize(value,p,price,net) for key,value in masks.items()}
        for name,sl in s.PERIODS.items():
            ref=report["periods"][name]["arms"][arm]["matched"]
            m.check(ref["n"]==int(chosen[sl].sum()),"Missing matches")
        result[arm]["equal_clock"]=equal_clock(eligible,leader,price,net)
        print(arm,result[arm]["equal_clock"])
    desc=a.ready94.load(u.ROOT/"audit.json")["descriptive_60"]
    raw=result["absolute60"]["all_pairs"]
    m.check(raw["n"]==desc["rows"] and raw["days"]==desc["days"] and raw["rate"]==desc["actual"],
            "Inconsistent record")
    m.atomic(ROOT/"audit.json",json.dumps(dict(paths=result,code=m.digest(m.BASE/"audit117.py"),
             report=m.digest(ROOT/"result.json")),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
