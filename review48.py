"""Rebuild trailing stops and partial fills from original spot minute ZIPs."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from datetime import datetime,timedelta
import json
import numpy as np
from intraday40 import ASSETS,PLAN,LAST,TICKET,circle,tether,digest,atomic,lower_priority
from verify40 import read,check,compare
from trail48 import SPEC,OUT


@lru_cache(maxsize=3)
def source(q,a,m):
    return (circle if q=="USDC" else tether)(a,m)


def reconstruct(r,budget):
    d = datetime.fromisoformat(r["decision"])
    q,a = r["quote"],r["asset"]
    month = source(q,a,d.strftime("%Y-%m"))
    offset = (d.day-1)*1440
    data = month[offset:offset+1440]
    minute = d.hour*60+d.minute
    check(minute%15==0 and minute<LAST*15,"Off clock")
    stop = offset+minute
    if stop<225:
        prev = (d-timedelta(days=1)).strftime("%Y-%m")
        window = np.concatenate((source(q,a,prev)[stop-225:],month[:stop]))
    else:
        window = month[stop-225:stop]
    prior = window.reshape(15,15,8)
    hi = prior[1:,:,1].max(1)
    lo = prior[1:,:,2].min(1)
    ref = prior[:-1,-1,3]
    tr = np.maximum.reduce((hi-lo,np.abs(hi-ref),np.abs(lo-ref)))
    width = np.clip(3*tr.mean()/prior[-1,-1,3],.006,.03)
    delay,share,slip = PLAN["scenarios"][r["scenario"]]
    first = minute+delay
    price = data[first,5]/data[first,4]
    paid = min(budget,share*data[first,7]*(1+slip)*(1+PLAN["fee"]))
    size = paid/price/(1+slip)/(1+PLAN["fee"])
    check(size>0 and budget>=10,"Invalid entry")
    closes = data[minute+14:LAST*15:15,3]
    peaks = np.maximum.accumulate(np.r_[price,closes])[1:]
    risk = closes<=price*.97
    trail = closes<=peaks*(1-width)
    step = int(np.flatnonzero(risk|trail| (np.arange(len(closes))==len(closes)-1))[0])
    reason = "risk" if risk[step] else "trail" if trail[step] else "close"
    check(reason==r["reason"],"Wrong exit")
    sale = first+15*(step+1)
    raw = data[sale:]
    prices = np.divide(raw[:,5],raw[:,4],out=raw[:,0].copy(),where=raw[:,4]>0)
    capacity = share*(raw[:,5]-raw[:,7])/prices
    filled = np.minimum(size,np.cumsum(capacity))
    k = min(len(filled)-1,int(np.searchsorted(filled,size*(1-1e-12))))
    residual = max(0.,size-filled[k])
    gross = np.diff(np.r_[0.,filled[:k+1]])@prices[:k+1]
    net = gross*(1-slip)*(1-PLAN["fee"])-paid
    compare(net,r["net"])
    compare(residual,r["residual"])
    if "width" in r:
        compare(width,r["width"])
        compare(sale+k-first,r["minutes"])
    else:
        compare(paid,r["cost"])
        compare(size,r["qty"])
        compare(gross,r["proceeds_before_costs"])
        for field,j in (("entry",first),("last_attempt",sale+k)):
            when = d+timedelta(minutes=j-minute)
            check(when.strftime("%Y-%m-%d %H:%M")==r[field],"Wrong fill minute")
    return residual>size*1e-10


def audit(out,models,*,paired=False):
    lower_priority()
    jobs = defaultdict(list)
    accounts = read("simulation.csv",out)
    previous,cash,counts = {},{},defaultdict(int)
    actual = read("trades.csv",out)
    fixed = read("fixed.csv",out) if paired else []
    originals = {}
    for model,path in models.items():
        if paired:
            for r in read("trades.csv",path):
                originals[model,r["quote"],r["scenario"],r["decision"]] = r
        with np.load(path/"scores.npz",allow_pickle=False) as f:
            dates = {datetime.utcfromtimestamp(int(t)/1000).date():i for i,t in enumerate(f["t"])}
            scores = {q:f[q] for q in ("USDC","USDT")}
        for r in actual:
            if model!=r["model"]:
                continue
            q,s = r["quote"],r["scenario"]
            key = model,q,s
            d = datetime.fromisoformat(r["decision"])
            p = scores[q][dates[d.date()],d.hour*4+d.minute//15]
            check(p.max()>0 and ASSETS[p.argmax()]==r["asset"],"Wrong purchase")
            compare(p.max(),r["forecast_bp"])
            check(previous.get(key,"")<r["decision"],"Concurrent entries")
            previous[key] = r["last_attempt"]
            before = cash.get(key,PLAN["initial_cash"])
            compare(r["budget"],min(TICKET,before*PLAN["limit"]))
            cash[key] = before+float(r["net"])
            counts[key]+=1
            jobs[q,r["asset"],r["decision"][:7]].append((r,float(r["budget"])))
    for r in fixed:
        control = originals.pop((r["model"],r["quote"],r["scenario"],r["decision"]))
        compare(control["net"],r["old_net"])
        check(r["asset"]==control["asset"],"Changed matched order")
        jobs[r["quote"],r["asset"],r["decision"][:7]].append((r,float(control["budget"])))
    check(not originals and sum(counts.values())==len(actual),"Incomplete records")
    expected = {(m,q,s) for m in models for q in ("USDC","USDT") for s in PLAN["scenarios"]}
    residuals = defaultdict(int)
    for group in sorted(jobs):
        for r,budget in jobs[group]:
            if reconstruct(r,budget) and "width" not in r:
                residuals[r["model"],r["quote"],r["scenario"]]+=1
    for r in accounts:
        key = r["model"],r["quote"],r["scenario"]
        expected.remove(key)
        compare(cash.get(key,10000.)-10000.,r["net"])
        compare(counts[key],r["trades"])
        compare(residuals[key],r["unfinished"])
    check(not expected,"Missing scenario")
    result = dict(accounts=len(accounts),trades=len(actual),matched=len(fixed),incomplete=sum(residuals.values()),
                  trades_sha=digest(out/"trades.csv"),source=digest(Path(__file__)))
    atomic(out/"audit.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    audit(OUT,{m:Path("reports")/m for m in SPEC["models"]},paired=True)
