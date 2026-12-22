"""Validate the timing fit and ledgers. Examine chronological USDT transfer before USDC."""
from collections import Counter
import csv
import json
import math
import numpy as np
import score149 as s
from score149 import ROOT,m,tr,e,prior


def read(name):
    with (ROOT/name).open(newline="") as src:
        return list(csv.DictReader(src))


def corpus():
    train=[]
    for row in read("training.csv"):
        key=row["day"],int(row["minute"]),row["asset"]
        m.check(key[0] in tr.h.TRAIN and m.stamp(key[0]) not in tr.h.spot.EXCLUDED and
                20<=key[1]<=1335 and key[1]%5==0 and key[2] in m.ASSETS,"Bad training key")
        train.append((*key,*(float(row[k]) for k in ("drop",*tr.NAMES,"early","wait"))))
    m.check(len(set(r[:2] for r in train))==len(train),"Repeated label")
    return train


def inspect(train):
    full=tr.fit(train)
    frozen=prior.LOAD(ROOT/"fit.json")
    for name in ("delta","prob"):
        for field in ("mean","sd","coef"):
            np.testing.assert_allclose(full[name][field],frozen[name][field],rtol=0,atol=1e-10)
    windows=[("2023-01-01","2023-07-01"),("2023-07-01","2024-01-01"),("2024-01-01","2024-03-31")]
    parts=[]
    for start,end in windows:
        fit=tr.fit([r for r in train if r[0]<start])
        held=[r for r in train if start<=r[0]<end]
        x=np.array([r[4:-2] for r in held])
        y=np.array([(r[-2]-r[-1])/(r[3]*tr.CAP) for r in held])
        pred=tr.model.predict(fit["delta"],x)
        prob=tr.model.predict(fit["prob"],x)
        parts.append(dict(start=start,until=end,n=len(held),early=int((pred>0).sum()),
            mse=float(np.mean((pred-y)**2)),zero=float(np.mean(y**2)),
            brier=float(np.mean((prob-(y>0))**2)),base=float(np.mean((fit["base"]-(y>0))**2))))
    deep=[r for r in train if r[3]>=.03]
    return dict(train=len(train),days=full["days"],deep=len(deep),deep_days=len({r[0] for r in deep}),
                median_drop=float(np.median([r[3] for r in train])),folds=parts)


def verify_ledgers(res):
    offers,fit=s.read()
    rows=read("trades.csv")
    compares={(r["level"],r["day"]):r for r in read("comparisons.csv")}
    m.check(len(compares)==199,"Missing pairs")
    groups={}
    for r in rows:
        day=r["day"]
        level,arm=r["level"],r["arm"]
        offer=offers[level][day]
        m.check((r["minute"],r["asset"])==(offer["minute"],offer["asset"]),"Changed proposal")
        early=arm=="early" or arm=="delta" and float(offer["delta"])>0 or arm=="prob" and float(offer["prob"])>.5
        lo,hi=(15,60) if early else (60,120)
        at=int(r["minute"])*60
        m.check(r["choice"]==("early" if early else "standard") and
                (at+lo)*10**6<=int(r["first"])<=int(r["last"])<(at+hi)*10**6 and
                (int(r["trigger"])+1)*60000000<=int(r["sell_first"])<=int(r["sell_last"])<86400000000,
                "Noncausal trade")
        ledger=groups.setdefault((level,r["cost"],r["seller"],arm),{})
        m.check(day not in ledger,"Duplicate entry")
        ledger[day]=float(r["net"])
    m.check(len(groups)==32,"Unexpected group count")
    for (level,sc,label,arm),values in groups.items():
        stats=res["groups"][level]["combined"][sc][label]["arms"][arm]["full"]
        m.check(len(values)==stats["filled"],"Fill mismatch")
        e.match(math.fsum(values.values()),stats["net"])
    out={}
    for level,items in offers.items():
        probs=[]
        targets=[]
        expected=[]
        drops=[]
        for day,item in items.items():
            pair=compares[level,day]
            for arm,field in (("standard","wait"),("early","early")):
                m.check(bool(pair[field])==(day in groups[level,"normal","model",arm]),"Missing fill")
            y=(float(pair["early"] or 0.)-float(pair["wait"] or 0.))/(500*float(item["drop"]))
            e.match(y,float(pair["target"]))
            probs.append(float(item["prob"]))
            targets.append(y)
            expected.append(float(item["delta"]))
            drops.append(float(item["drop"]))
        stats=res["groups"][level]["diagnostic"]
        e.match(np.mean((np.array(probs)-(np.array(targets)>0))**2),stats["brier"])
        e.match(np.mean((np.array(expected)-targets)**2),stats["mse"])
        out[level]=dict(min_prob=min(probs),max_prob=max(probs),median_drop=float(np.median(drops)),
                        min_gain=min(expected),max_gain=max(expected))
    return dict(trades=len(rows),levels=out)


def compare_proxy(train):
    source=tr.b.h.archive.load()
    labels={r[:3]:r[-2:] for r in train}
    n=0
    for day,record in source["old_usdt"].items():
        proposal=record["signal"]
        if not proposal or day not in tr.h.TRAIN:
            continue
        t=proposal["immediate"]
        book=tr.p.proxy.minutes(tr.p.proxy.raw_event("USDT",day,proposal))
        pair=labels[day,t,proposal["asset"]]
        for i in (0,1):
            e.match(pair[i],tr.outcome(book,t,i))
        n+=1
    _,books,x,models=e.inputs()
    rows=[]
    for day,(market,key) in sorted(books.items()):
        record=source["old_usdc" if day in source["old_usdc"] else "prints"][day]["signal"]
        m.check((day,record["immediate"],record["asset"])==key,"Old event mismatched")
        proxy=tr.p.proxy.minutes(tr.p.proxy.raw_event("USDC",day,record))
        approx=[tr.outcome(proxy,key[1],j) for j in (0,1)]
        actual=[]
        for arm in ("early","standard"):
            tx=s.f.checked(market,key,tr.CAP,e.RULES["normal"],"ten",x,models,s.f.CLOCKS[arm])
            actual.append(tx.net if tx else 0.)
        rows.append((*key,*approx,*actual,approx[0]-approx[1],actual[0]-actual[1]))
    path=ROOT/"proxy.csv"
    m.save_csv(path,"day minute asset estimated_early estimated_wait early wait estimated_delta delta",rows)
    estimated,real=np.array([row[-2:] for row in rows]).T
    return dict(train_first=n,events=len(rows),sha=m.digest(path),
                estimated=float(estimated.sum()),real=float(real.sum()),
                reversed=int((estimated*real<0).sum()),ties=int((estimated*real==0).sum()),
                mae=float(np.abs(estimated-real).mean()))


def run():
    res=prior.LOAD(ROOT/"result.json")
    m.check(s.version()==res["code"] and all(m.digest(ROOT/k)==v for k,v in res["files"].items()),"Run changed")
    train=corpus()
    result=dict(source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit149.py"),
                **inspect(train),**verify_ledgers(res),proxy=compare_proxy(train))
    m.atomic(ROOT/"audit.json",json.dumps(result,indent=2,allow_nan=False))
    print(result)


if __name__=="__main__":
    run()
