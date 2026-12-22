"""Count USDC event days and record first timestamps, with no future-return labels."""
from concurrent.futures import ProcessPoolExecutor
import json
import numpy as np
import shocks103 as s
from shocks103 import m,a
from candles92 import monthly

ROOT=m.BASE/"reports/events107"
LEVELS=(1,2,3)


def first(raw,level):
    m.check(raw.shape==(1440,8,8) and level in LEVELS,"Bad event grid")
    close=raw[4:1335:5,:,3]
    active=raw[:1335,:,5].reshape(267,5,8).sum(1)>0
    eligible=(close[3:]<=close[:-3]*(1-level/100))&active[3:]&active[:-3]
    where=np.flatnonzero(eligible.sum(1)>=4)
    if not len(where):
        return None
    i=int(where[0])
    changes=close[i+3]/close[i]-1
    k=int(np.argmin(np.where(eligible[i],changes,np.inf)))
    return (5*(i+4),m.ASSETS[k],int(eligible[i].sum()),float(changes[k]))


def month(period):
    days=s.dates(period+"-01",min(s.spot_archive.following(period)+"-01",s.END))
    hashes={}
    panel=[]
    for k in m.ASSETS:
        if period=="2026-12":
            arrays=[]
            for d in days:
                raw,hashes[d+"-"+k]=m.candles(d,k)
                arrays.append(raw)
            panel.append(np.concatenate(arrays))
        else:
            raw,hashes[s.usdc28.name(k,period)]=monthly(k,period)
            panel.append(raw)
    x=np.stack(panel,axis=1).reshape(len(days),1440,8,8)
    m.check(np.isfinite(x).all() and (x[:,:,:,3]>0).all(),"Missing candles")
    return {d:{v:first(raw,v) for v in LEVELS} for d,raw in zip(days,x,strict=True)},hashes


def run():
    data=s.load()
    prior={**data["old_usdc"],**data["prints"]}
    inputs=a.ready94.load(s.ROOT/"signals.json")["archives"]
    periods=sorted(set(d[:7] for d in prior))
    events={}
    with ProcessPoolExecutor(max_workers=3,initializer=m.lower_priority) as pool:
        for rows,hashes in pool.map(month,periods):
            m.check(all(inputs[k]==v for k,v in hashes.items()),"Different candle source")
            events.update(rows)
    m.check(tuple(events)==tuple(prior),"Incomplete scan")
    totals={}
    rows=[]
    for day,entries in events.items():
        ref=prior[day]["signal"]
        m.check(entries[3]==((ref["immediate"],ref["asset"],ref["breadth"],ref["drop"]) if ref else None),
                "Changed 3 percent event")
        for level,pick in entries.items():
            if pick:
                rows.append([day,level,*pick])
    for key in ("old_usdc","prints","combined"):
        days=events if key=="combined" else data[key]
        totals[key]={v:sum(events[d][v] is not None for d in days) for v in LEVELS}
    ROOT.mkdir(exist_ok=True,parents=True)
    file=ROOT/"events.csv"
    m.save_csv(file,"day level minute asset breadth change",rows)
    info=dict(counts=totals,source=m.digest(s.ROOT/"signals.json"),script=m.digest(m.BASE/"events107.py"),
              digest=m.digest(file),days=len(events))
    m.atomic(ROOT/"inventory.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    m.lower_priority()
    run()
