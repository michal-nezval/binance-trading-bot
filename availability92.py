"""Audit reconstructed L2 cuts and measure missingness against Binance price ranges.

The archive quality labels are retrospective diagnostics, never trading signals.
"""
import argparse
from collections import Counter,defaultdict
import csv
import gzip
import hashlib
import json
import math
import numpy as np

import market92 as m
import replay32 as b


STATES=("snapshot","updates","gap","empty","shallow","stale")


def decode(row,expected):
    m.check(len(row)==25 and int(row[0])==expected,"Wrong L2 time or width")
    _,source,state,event,receipt,*levels=row
    m.check(source in ("snapshot","updates","excluded") and
            ((source=="excluded")==(state=="gap")),"Wrong L2 source")
    m.check(state in ("ok","shallow","gap","empty","stale"),"Unknown L2 status")
    if state in ("ok","shallow"):
        m.check(0<expected*1_000_000-int(receipt)<=3_000_000_000 and
                0<=expected-int(event)<=3000,"Late or stale L2")
    else:
        m.check(not event and not receipt,"Unexpected time on missing data")
    if state!="ok":
        m.check(not any(levels),"Unexpected levels on unavailable L2")
        return state
    vals=list(map(float,levels))
    asks,bids=vals[::4],vals[2::4]
    m.check(all(x>0 and math.isfinite(x) for x in vals) and asks[0]>bids[0]
            and all(a<c and d>e for a,c,d,e in zip(asks,asks[1:],bids,bids[1:])),
            "Invalid price ladder")
    return source


def inspect(day,asset,index,version):
    path=b.ROOT/f"{day}-{asset}USDC.csv.gz"
    meta=json.loads(path.with_suffix(".json").read_text())
    hours=[index.get((day,asset,h)) for h in range(24)]
    key=hashlib.sha256(json.dumps([day,asset,hours,version],sort_keys=True).encode()).hexdigest()
    m.check(meta["key"]==key and meta["digest"]==b.digest(path),f"Changed L2 {path.name}")
    start=m.stamp(day)
    with gzip.open(path,"rt",encoding="ascii",newline="") as src:
        reader=csv.reader(src)
        m.check(next(reader)==b.HEADER,"Wrong book header")
        states=[decode(row,start+i*300_000) for i,row in enumerate(reader,1)]
    m.check(len(states)==288 and Counter(states)==meta["counts"],"Incorrect L2 totals")
    for i,state in enumerate(states):
        source=hours[i//12]
        m.check((source is None)==(state=="gap"),"Unexplained L2 gap")
        if source and source[0] is not None:
            m.check(state!="updates","Snapshot missing")
    return states,(meta["digest"],key)


def groups(prices):
    blocks=prices.reshape(288,5,8)
    span=blocks[:,:,1].max(axis=1)/blocks[:,:,2].min(axis=1)-1
    m.check(np.isfinite(span).all() and (span>=0).all(),"Bad reference range")
    return np.where(blocks[:,:,6].sum(axis=1)==0,"no_trades",
                    np.where(span>=0.005-1e-14,"range_ge_50bp","range_lt_50bp"))


def audit(preview=False):
    version={name:b.digest(b.BASE/name) for name in b.SOURCES}
    status=json.loads(b.STATUS.read_text())
    ledger={}
    if not preview:
        m.check(status["state"]=="done" and not status["errors"],"L2 reconstruction still pending")
        m.check(json.loads((b.OUT/"sources.json").read_text())==version,"Changed L2 builder")
        with (b.OUT/"days.csv").open(newline="") as src:
            for r in csv.DictReader(src):
                key=r["day"],r["asset"]
                m.check(key not in ledger,"Duplicate L2 report")
                ledger[key]=r["digest"],r["key"]
    index=b.inventory()
    # Keep a common set of UTC days for all assets, even during preview.
    days=[d for d in m.DAYS if all((b.ROOT/f"{d}-{a}USDC.csv.json").exists() for a in m.ASSETS)]
    m.check(days and (preview or len(days)==540),"Incomplete L2 days")
    available=np.zeros((len(days),288),dtype=int)
    counts=defaultdict(Counter)
    inputs={}
    for asset in m.ASSETS:
        for i,day in enumerate(days):
            states,file=inspect(day,asset,index,version)
            if not preview:
                m.check(file==ledger.pop((day,asset)),"L2 report mismatch")
            ref,sha=m.candles(day,asset)
            inputs[f"{day}-{asset}"]=[*file,sha]
            available[i]+=np.isin(states,STATES[:2])
            counts["all","all"].update(states)
            counts["asset",asset].update(states)
            counts["month",day[:7]].update(states)
            counts["weekday",str(m.date.fromisoformat(day).isoweekday())].update(states)
            for state,category in zip(states,groups(ref),strict=True):
                counts["range",category][state]+=1
                counts[asset,category][state]+=1
    total=counts["all","all"]
    m.check(not ledger and sum(total.values())==len(days)*288*8,"L2 grid mismatch")
    if not preview:
        m.check(total==status["counts"] and len(inputs)==status["completed"]==status["total"],
                "L2 summary mismatch")
    rows=[]
    for (group,name),values in sorted(counts.items()):
        n=sum(values.values())
        usable=values["updates"]+values["snapshot"]
        rows.append([group,name,n,usable,usable/n,*[values[k] for k in STATES]])
    report=dict(mode="preview" if preview else "audit",days=len(days),cuts_per_asset=len(days)*288,
                totals=total,simultaneous=np.bincount(available.ravel(),minlength=9).tolist(),
                inputs=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest(),
                script=m.digest(m.BASE/"availability92.py"))
    prefix="book-"+report["mode"]
    m.save_csv(m.OUT/f"{prefix}.csv","group name cuts usable share "+" ".join(STATES),rows)
    m.atomic(m.OUT/f"{prefix}.json",json.dumps(report,indent=2))
    print(report)
    for r in rows:
        if r[0]=="range":
            print(*r[:5])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--preview",action="store_true")
    m.lower_priority()
    m.OUT.mkdir(parents=True,exist_ok=True)
    audit(parser.parse_args().preview)
