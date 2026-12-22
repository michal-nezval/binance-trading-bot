"""Build only predictors. Preview exercises the causal clock without publishing a dataset."""
import argparse
from hashlib import sha256
import json

import market92 as m
import numpy as np
import signals93 as s

OUT=m.BASE/"reports/signals93"
CACHE=m.BASE/"data/signals93"
CODE=("panel93.py","signals93.py","regime26.py","periodic27_data.py",*m.FILES)


def sources():
    return {f:m.digest(m.BASE/f) for f in CODE}


def verified():
    checks=json.loads((m.OUT/"checks.json").read_text())
    m.check(checks["state"]=="checked","Await both quality audits")
    for k,target in (("minutes","audit.json"),("book","book-audit.json")):
        info=checks["results"][k]
        m.check(info["state"]=="checked" and info["sha256"]==m.digest(m.OUT/target),
                "Unverified quality report")
    audit=json.loads((m.OUT/"audit.json").read_text())
    path=m.OUT/"verified.json"
    m.check(audit["manifest"]==m.digest(path),"Changed minute manifest")
    manifest=json.loads(path.read_text())
    m.check(manifest["sources"]==m.sources() and manifest["columns"]==list(m.COLUMNS),
            "Minute definitions changed")
    return manifest["files"]


def read_month(days,manifest,index):
    month=days[0][:7]
    paths=[m.CACHE/f"{asset}USDC-{month}.npz" for asset in m.ASSETS]
    if manifest is None and not all(p.with_suffix(".json").exists() for p in paths):
        return None
    panel=np.empty((len(days),1440,len(m.ASSETS),len(m.COLUMNS)))
    hashes={}
    for k,(asset,path) in enumerate(zip(m.ASSETS,paths,strict=True)):
        meta=json.loads(path.with_suffix(".json").read_text())
        entries=[(d,*index[d,asset]) for d in days]
        key=sha256(json.dumps([entries,m.sources()],sort_keys=True).encode()).hexdigest()
        h=m.digest(path)
        m.check(h==meta["digest"] and key==meta["key"] and (manifest is None or manifest[path.name]==h),
                f"Changed input {path.name}")
        with np.load(path,allow_pickle=False) as z:
            m.check(z["days"].tolist()==days and tuple(z["columns"])==m.COLUMNS and
                    z["asset"].item()==asset,"Misaligned shards")
            panel[:,:,k]=z["values"]
        hashes[path.name]=h
    return panel,hashes


def compare(history,day,closes,all_points=False):
    start=m.stamp(day)-s.DAY
    cuts=start+s.DAY+np.arange(288,dtype=np.int64)*300000
    x=s.features(history,start,cuts,closes)
    points=range(len(cuts)) if all_points else (0,1,2,143,287)
    for i in points:
        single=history[i*5:i*5+1440]
        now=s.features(single,start+i*300000,cuts[i:i+1],closes)
        np.testing.assert_array_equal(x[i],now[0])
    # This day's BTC close would be a look-ahead error, even at 23:55.
    # Change all prices and all flows at and after a moving intraday boundary.
    boundary=int((start//s.DAY*71)%288)
    altered=history.copy()
    altered[1440+boundary*5:]=np.nan
    prefix=s.features(altered,start,cuts[:boundary+1],{**closes,start+s.DAY:np.nan})
    np.testing.assert_array_equal(x[:boundary+1],prefix)
    for w in (15,60):
        np.testing.assert_allclose(x[:,:,s.FIELDS.index(f"r{w}")],
                                   x[:,:,s.FIELDS.index(f"move_{w}m")],rtol=0,atol=1e-7)
    return cuts,x,len(points),boundary+1


def run(preview):
    version=sources()
    manifest=None if preview else verified()
    index=m.inventory()
    OUT.mkdir(parents=True,exist_ok=True)
    if not preview:
        CACHE.mkdir(parents=True,exist_ok=True)
        m.check(m.shutil.disk_usage(CACHE).free>m.FLOOR+1_000_000_000,"Low disk space")
    prior=None
    closes={}
    warm={}
    first=m.date.fromisoformat(m.DAYS[0])
    for i in range(199,0,-1):
        day=(first-m.timedelta(days=i)).isoformat()
        rows,h=m.candles(day,"BTC")
        closes[m.stamp(day)]=rows[-1,3]
        warm[day[:7]]=h
    inputs={}
    outputs={}
    days_checked=[]
    counts=dict(single=0,prefix=0)
    for month in sorted({d[:7] for d in m.DAYS}):
        days=[d for d in m.DAYS if d[:7]==month]
        raw=read_month(days,manifest,index)
        if raw is None:
            break
        panel,hashes=raw
        inputs.update(hashes)
        blocks=[]
        dates=[]
        for day,data in zip(days,panel,strict=True):
            if prior is not None:
                cuts,x,n,k=compare(np.concatenate([prior,data]),day,closes,
                                   all_points=not blocks)
                blocks.append(x)
                dates.append(cuts)
                counts["single"]+=n
                counts["prefix"]+=k
                days_checked.append(day)
            closes[m.stamp(day)]=data[-1,0,3]
            prior=data.copy()
        if not preview:
            path=CACHE/f"{month}.npz"
            tmp=path.with_suffix(".part")
            with tmp.open("wb") as stream:
                np.savez(stream,x=np.stack(blocks),t=np.stack(dates),fields=s.FIELDS,assets=m.ASSETS)
            tmp.replace(path)
            outputs[path.name]=m.digest(path)
        print(month,len(days_checked),flush=True)
    m.check(days_checked and sources()==version,"Missing data or source changes")
    if not preview:
        m.check(days_checked==list(m.DAYS[1:]) and verified()==inputs,"Incomplete feature set")
    name="preview" if preview else "inputs"
    report=dict(mode=name,days=len(days_checked),first=days_checked[0],last=days_checked[-1],
                fields=s.FIELDS,assets=m.ASSETS,checked_cutoffs=counts,
                observations=len(days_checked)*288*len(m.ASSETS),
                sources=version,inputs=inputs,warm=warm,outputs=outputs)
    m.atomic(OUT/f"{name}.json",json.dumps(report,indent=2))
    print(report["observations"],counts)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--preview",action="store_true")
    m.lower_priority()
    run(parser.parse_args().preview)
