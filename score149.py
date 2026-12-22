"""Evaluate already-frozen choices at actual USDC prints; preserve missed and partial fills."""
import csv
from functools import lru_cache
import json
import numpy as np
import timing149 as tr
import score148 as base
from timing149 import ROOT,LEVELS,CAP,m,b
from score148 import e,f,prior

ARMS=("standard","early","delta","prob")
SELLERS={"model":"learned","ten":"ten"}


def version():
    return dict(base.version(),**{k:m.digest(m.BASE/k) for k in (
        "score149.py","reports/timing149/inputs.json","reports/fast148/result.json","reports/fast148/audit.json")})


def choose(arm,row):
    m.check(arm in ARMS,"Bad policy")
    if arm in ("early","standard"):
        return arm
    return "early" if float(row[arm])>(.5 if arm=="prob" else 0.) else "standard"


def read():
    meta=prior.LOAD(ROOT/"inputs.json")
    m.check(meta["code"]==tr.version() and all(m.digest(ROOT/k)==v for k,v in meta["files"].items()),
            "Forecasts changed")
    fit=prior.LOAD(ROOT/"fit.json")
    proposals={level:{} for level in LEVELS}
    with (ROOT/"predictions.csv").open(newline="") as file:
        for row in csv.DictReader(file):
            offers=proposals[row["level"]]
            day=row["day"]
            m.check(day not in offers and day>fit["last"],"Forecast leakage")
            predicted=tr.forecast(fit,np.array([float(row[k]) for k in tr.NAMES]))
            np.testing.assert_allclose(predicted,[float(row[k]) for k in ("delta","prob")],atol=1e-12)
            offers[day]=row
    return proposals,fit


def design(offers,schedule,level):
    blocks={w:{day:dict(signal=None) for day in dates} for w,dates in b.WINDOWS.items()}
    keys={}
    for day,items in schedule.items():
        if level in items:
            t,k=items[level]
            asset=m.ASSETS[k]
            row=offers[day]
            m.check((int(row["minute"]),row["asset"])==(t,asset),"New proposal")
            keys[day]=(day,t,asset)
            for events in blocks.values():
                if day in events:
                    events[day]["signal"]=dict(immediate=t,asset=asset)
    m.check(set(offers)==set(keys),"Unmatched forecast")
    return blocks,keys


def diagnostics(rows,fit):
    y=np.array([r[-1] for r in rows])
    pred=np.array([r[4] for r in rows])
    prob=np.array([r[5] for r in rows])
    fast=pred>0
    return dict(n=len(y),early=int(fast.sum()),correct_early=int(((y>0)&fast).sum()),
                better_early=int((y>0).sum()),better_wait=int((y<0).sum()),
                wrong_wait=int(((y>0)&~fast).sum()),wrong_early=int(((y<0)&fast).sum()),
                early_empty=sum(r[6] is None for r in rows),wait_empty=sum(r[7] is None for r in rows),
                mse=float(np.mean((pred-y)**2)),zero=float(np.mean(y**2)),
                brier=float(np.mean((prob-(y>0))**2)),base=float(np.mean((fit["base"]-(y>0))**2)))


def paired(offers,order,fit):
    rows=[]
    for day,row in offers.items():
        delta,prob=map(float,(row["delta"],row["prob"]))
        a,c=[order(day,CAP,"normal","learned",arm) for arm in ("early","standard")]
        net=lambda tx:tx.net if tx else 0.
        y=(net(a)-net(c))/(CAP*float(row["drop"]))
        rows.append((row["level"],day,row["minute"],row["asset"],delta,prob,
                     a.net if a else None,c.net if c else None,a.reason if a else "",c.reason if c else "",y))
    return rows,diagnostics(rows,fit)


def replay(events,offers,order,sc,name):
    accounts={}
    count=0
    results={}
    for arm in ARMS:
        def trade(day,t,budget,cost):
            m.check(int(offers[day]["minute"])==t,"Signal changed")
            return order(day,budget,cost,name,choose(arm,offers[day]))
        main=accounts[arm]=e.z.replay(events,trade,CAP,sc)
        skip=tuple(sorted(main.daily,key=main.daily.get,reverse=True)[:3])
        alt=e.z.replay(events,trade,CAP,sc,skip)
        count+=e.capacity.verify(events,{(str(CAP),sc,"standard"):main,(str(CAP),sc,"ex3"):alt})
        results[arm]=dict(full=e.z.describe(main),ex3=e.z.describe(alt))
    bounds={arm:base.bounds(accounts["delta"],accounts[arm]) for arm in ("standard","early")}
    return accounts,dict(arms=results,vs=bounds),count


def failures(primary):
    errors=[]
    scores=primary["diagnostic"]
    if scores["mse"]>=scores["zero"]:
        errors.append("mse")
    if scores["brier"]>=scores["base"]:
        errors.append("brier")
    for w in b.WINDOWS:
        for sc in prior.COSTS:
            item=primary[w][sc]["model"]
            for kind,v in item["arms"]["delta"].items():
                if v["net"]<=0 or v["halt"] or v["residual"]:
                    errors.append("/".join((w,sc,kind,"stability")))
            for arm,v in item["vs"].items():
                if v["net"]<=0 or (w=="combined" and sc=="normal" and v["low"]<=0):
                    errors.append("/".join((w,sc,arm)))
    return errors


def run():
    code=version()
    proof=prior.LOAD(base.ROOT/"audit.json")
    control=prior.LOAD(base.ROOT/"result.json")
    m.check(proof["source"]==m.digest(base.ROOT/"result.json") and control["code"]==base.version(),"Bad 148")
    proposals,fit=read()
    schedule,x,models,early,files=e.prior.r.inputs()
    groups={}
    comparisons=[]
    trades=[]
    checked=references=0
    for level,offers in proposals.items():
        blocks,keys=design(offers,schedule,level)
        @lru_cache(None)
        def market(day):
            _,_,asset=keys[day]
            if day in blocks["old_usdc"]:
                src=e.prior.r.f
                file=src.path(day,asset)
                return src.tape.read(file,day,asset,early[file.name])
            return e.r.tape.read(day,asset,files)
        @lru_cache(None)
        def order(day,budget,sc,name,arm):
            return f.checked(market(day),keys[day],budget,e.RULES[sc],name,x,models,f.CLOCKS[arm])
        rows,diag=paired(offers,order,fit)
        comparisons.extend(rows)
        print(level,diag,flush=True)
        group=groups[level]={"diagnostic":diag}
        for w,events in blocks.items():
            group[w]={}
            for sc in prior.COSTS:
                items=group[w][sc]={}
                for label,name in SELLERS.items():
                    acc,result,n=replay(events,offers,order,sc,name)
                    items[label]=result
                    checked+=n
                    if level=="broad3":
                        old=control["groups"][w][sc][label]["arms"]
                        for arm in ("early","standard"):
                            for kind,v in result["arms"][arm].items():
                                for k,value in v.items():
                                    if isinstance(value,float):
                                        e.match(value,old[arm][kind][k])
                                    else:
                                        m.check(value==old[arm][kind][k],"Mismatch 148 "+k)
                                references+=1
                    if w=="combined":
                        for arm,account in acc.items():
                            for day,t,k,cap,tx in account.ledger:
                                trades.append((level,sc,label,arm,day,t,k,choose(arm,offers[day]),cap,tx.paid,
                                               tx.buy_first,tx.buy_last,tx.trigger,tx.reason,tx.sell_first,tx.sell_last,tx.net))
                print(w,sc,{k:round(v["full"]["net"],2) for k,v in items["model"]["arms"].items()},flush=True)
        order.cache_clear()
        market.cache_clear()
    m.check(code==version() and references==48,"Changed code or controls")
    m.save_csv(ROOT/"comparisons.csv","level day minute asset delta prob early wait early_reason wait_reason target",comparisons)
    m.save_csv(ROOT/"trades.csv","level cost seller arm day minute asset choice budget paid first last trigger reason sell_first sell_last net",trades)
    errors=failures(groups["broad3"])
    hashes={k:m.digest(ROOT/k) for k in ("trades.csv","comparisons.csv")}
    result=dict(code=code,files=hashes,groups=groups,checked=checked,references=references,passed=not errors,errors=errors)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(checked,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
