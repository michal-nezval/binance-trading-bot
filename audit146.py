"""Reproduce the selection from minute print sums and actual L2 snapshots."""
import csv
import json
import numpy as np
import score146 as z
from score146 import h,ROOT,m,a


def select(raw):
    # Independent 64-bit calculation on the full verified minute grid.
    t=np.arange(20,1336,5)
    bars=raw[:1335].reshape(-1,5,8,18)[3:]
    q=bars[:,:,:,5].sum(1)
    selling=q-2*bars[:,:,:,7].sum(1)
    flags=(raw[t-6,:,3]<=raw[t-20,:,0]*.99)&(raw[t-1,:,3]>=raw[t-5,:,0])&(q>=50000)&(
        selling>=q/3)&(bars[:,:,:,6]>0).all(1)
    for i in np.flatnonzero(flags.any(1)):
        k=max(np.flatnonzero(flags[i]),key=lambda asset:selling[i,asset])
        return int(t[i]),int(k)


def state(snapshots):
    if not np.isfinite(snapshots).all():
        return "missing"
    def quote(levels):
        p=levels.reshape(5,4)
        return p[0,0]+p[0,2],sum(price*size for _,_,price,size in p)
    old,now=map(quote,snapshots)
    return "confirmed" if old[0]<=now[0] and old[1]<=now[1] else "rejected"


def run():
    report=a.ready94.load(ROOT/"result.json")
    m.check(report["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in report["files"].items()),
            "Changed trial")
    events=h.read()
    book=h.data.book
    a.ready94.book_inputs()
    _,source,edits=book.plans(False)
    hashes=a.ready94.load(m.OUT/"verified.json")["files"]
    checked=count=0
    for month in sorted(set(d[:7] for d in h.DAYS)):
        days=[d for d in m.DAYS if d.startswith(month)]
        blocks=[]
        for k in m.ASSETS:
            path=m.CACHE/f"{k}USDC-{month}.npz"
            m.check(m.digest(path)==hashes[path.name],"Different prints")
            with np.load(path,allow_pickle=False) as src:
                m.check(src["days"].tolist()==days and tuple(src["columns"])==m.COLUMNS,"Bad clock")
                blocks.append(src["values"])
        for d,raw in zip(days,np.stack(blocks,axis=2),strict=True):
            if d not in events:
                continue
            checked+=1
            g=events[d]
            choice=select(raw)
            m.check(choice==g.get("base"),"Signal discrepancy "+d)
            if choice:
                t,k=choice
                key=d,m.ASSETS[k]
                panel=book.merge(*key,source[key],edits[key])[0]
                actual=state(panel[t//5-2:t//5])
                expected="confirmed" if "confirmed" in g else "rejected" if "known" in g else "missing"
                m.check(actual==expected,"Snapshot discrepancy "+d)
                count+=1
    m.check(checked==len(h.DAYS) and count==sum("base" in g for g in events.values()),"Missing validation")
    with (ROOT/"fixed.csv").open(newline="") as src:
        rows=list(csv.DictReader(src))
    summaries={}
    for branch in ("confirmed","rejected","missing"):
        group=[r for r in rows if r["group"]==branch and r["scenario"]=="normal"]
        totals={k:sum(float(r[k]) for r in group) for k in ("paid","gross","fees","slip","net")}
        summaries[branch]=dict(n=len(group),**totals,per_1000=1000*totals["net"]/totals["paid"] if totals["paid"] else None)
    a0=report["groups"]["combined"]["normal"]["arms"]
    ratios={k:1000*v["standard"]["net"]/v["standard"]["paid"] for k,v in a0.items()}
    audit=dict(source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit146.py"),days=checked,signals=count,
               fixed=summaries,account_per_1000=ratios)
    m.atomic(ROOT/"audit.json",json.dumps(audit,indent=2,allow_nan=False))
    print(audit)


if __name__=="__main__":
    m.lower_priority()
    run()
