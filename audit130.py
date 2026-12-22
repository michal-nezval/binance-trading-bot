"""Reconstruct signals using separate regressions and reconcile both types of ledgers."""
import json
import csv
from collections import defaultdict
import numpy as np
import score130 as z
from score130 import h,m,ROOT,WINDOWS,SCENARIOS,ARMS


def check_older():
    panel=h.panel()
    rows=iter(h.read())
    n=0
    for i,day in enumerate(h.OLD,28):
        past=panel[i-28:i,:286:3]
        delta=np.diff(np.log(past[...,1]),axis=1).reshape(-1,8)
        valid=past[...,2]>0
        both=(valid[:,:-1]&valid[:,1:]).reshape(-1,8)
        betas=[]
        for k in range(2,8):
            use=both[:,[0,1,k]].all(1)
            betas.append(np.linalg.lstsq(delta[use,:2].mean(1,keepdims=True),delta[use,k],rcond=None)[0][0])
        last=-100
        for t in range(20,1336,5):
            j=t//5-1
            base,now=panel[i,[j-3,j]]
            if (np.minimum(base[:,2],now[:,2])<=0).any() or (now[:2,1]/base[:2,1]<1.01).any():
                continue
            change=np.log(now[:,1])-np.log(base[:,1])
            gap=np.array(betas)*change[:2].mean()-change[2:]
            if gap.max()<2*h.c.COST:
                continue
            r=next(rows)
            k=gap.argmax()
            m.check((r["day"],int(r["minute"]),r["lag"],r["front"],int(r["repeat"]))==
                    (day,t,m.ASSETS[k+2],m.ASSETS[2+gap.argmin()],int(t-last<=60)) and
                    abs(float(r["beta"])-betas[k])<1e-10 and abs(float(r["gap"])-gap[k])<1e-10,"Bad signal")
            last=t
            n+=1
    m.check(next(rows,None) is None,"Unmatched signals")
    return n


def read(name):
    with (ROOT/(name+".csv")).open(newline="") as src:
        yield from csv.DictReader(src)


def journals(info):
    events=z.schedule()
    expected={(d,int(r["minute"]),role):r[role] for d,(_,repeat) in events.items()
              for r in repeat for role in ("lag","front")}
    count=len(expected)
    for r in read("pairs"):
        m.check(expected.pop((r["day"],int(r["minute"]),r["role"]))==r["asset"],"Wrong pair")
    m.check(not expected,"Lost pair")
    daily=defaultdict(dict)
    orders=defaultdict(list)
    for name in ("orders","daily"):
        for r in read(name):
            key=tuple(r[k] for k in ("window","scenario","arm","sample"))
            if name=="orders":
                orders[key].append(r)
            else:
                m.check(r["day"] not in daily[key],"Duplicate date")
                daily[key][r["day"]]=float(r["net"])
    checked=0
    for w,days in WINDOWS.items():
        for sc in SCENARIOS:
            for arm in ARMS:
                ref=info["periods"][w]["scenarios"][sc]["arms"][arm]
                full=daily[w,sc,arm,"all"]
                m.check(sorted(full,key=full.get,reverse=True)[:3]==ref["omitted"],"Bad exclusions")
                for tag in ("all","ex3"):
                    key=w,sc,arm,tag
                    net=dict.fromkeys(days,0.)
                    txs=orders.pop(key,[])
                    for t in txs:
                        d=t["day"]
                        m.check(tag=="all" or d not in ref["omitted"],"Excluded trade")
                        options=events[d][int(arm!="original")]
                        m.check(any(r["minute"]==t["minute"] and r["front" if arm=="front" else "lag"]==t["asset"]
                                    for r in options),"Impossible trade")
                        net[d]+=float(t["net"])
                    obs=daily.pop(key)
                    m.check(tuple(obs)==tuple(days) and len(txs)==ref[tag]["submitted"] and
                            sum(t["filled"]=="True" for t in txs)==ref[tag]["filled"] and
                            abs(sum(net.values())-ref[tag]["net"])<1e-7,"Ledger mismatch")
                    np.testing.assert_allclose(list(net.values()),list(obs.values()),atol=1e-8,rtol=0.)
                    checked+=1
    m.check(not daily and not orders,"Unknown model")
    return checked,count


if __name__=="__main__":
    m.lower_priority()
    path=ROOT/"result.json"
    info=h.a.ready94.load(path)
    m.check(info["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad results")
    checks,pairs=journals(info)
    stats=dict(older_signals=check_older(),accounts=checks,alternatives=pairs,
               source=m.digest(path),code=m.digest(m.BASE/"audit130.py"))
    m.atomic(ROOT/"audit.json",json.dumps(stats,indent=2))
    print(stats)
