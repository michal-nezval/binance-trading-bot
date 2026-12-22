"""Rebuild the simple clock from minutes and check the number of active days as a confounder."""
import csv
import json
import numpy as np
from cross118 import a,m,d,K,ROOT,CALENDAR,s,read,version


def movement(op,close):
    m.check(len(op)==len(close) and len(op)%1440==0 and len(op)>=2880,"Incomplete minute days")
    ends=np.arange(1,len(op)//1440)[:,None]*1440+np.arange(K)[None,:]*5
    starts=ends[...,None]-15*np.arange(16,0,-1)
    bars=np.log(close[starts+14]/op[starts])
    last=bars[...,-1].astype(np.float32).astype(float)
    vol=bars.std(-1).astype(np.float32).astype(float)
    return -last/np.maximum(vol,.003)


def reconstruct():
    files=a.panel.verified()
    first=m.DAYS.index(CALENDAR[0])-1
    dates=m.DAYS[first:]
    rebuilt=np.empty((len(CALENDAR),K,d.W))
    for k,asset in enumerate(m.ASSETS):
        stacks=[]
        for month in sorted({t[:7] for t in dates}):
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==files[path.name],"Changed input")
            with np.load(path,allow_pickle=False) as z:
                days=z["days"].tolist()
                used=[day for day in dates if day[:7]==month]
                offset=days.index(used[0])
                m.check(days[offset:]==used and tuple(z["columns"])==m.COLUMNS and
                        z["asset"].item()==asset,"Wrong times")
                stacks.append(z["values"][offset:,:,[0,3]].copy())
        minute=np.concatenate(stacks).reshape(-1,2)
        rebuilt[:,:,k]=movement(*minute.T)
    return rebuilt


def subsample(stock,target):
    """Sample full active days of the simple clock, matching months, no replacement.
    Use stored daily P/L, without a new account replay. Not a significance test.
    """
    months=sorted({day[:7] for day in target})
    rng=np.random.default_rng(118)
    sample=np.zeros(10000)
    support={}
    observed=0.
    for month in months:
        pool=[v for day,v in stock.items() if day[:7]==month]
        chosen=[v for day,v in target.items() if day[:7]==month]
        n=len(chosen)
        support[month]=[len(pool),n]
        if n>len(pool):
            return dict(comparable=False,insufficient=month)
        observed+=sum(chosen)
        ranks=rng.random((len(sample),len(pool)))
        sample+=np.array(pool)[np.argpartition(ranks,n-1,axis=1)[:,:n]].sum(1)
    return dict(comparable=True,support=support,active=len(target),actual=observed,
                random_mean=float(sample.mean()),interval=np.quantile(sample,[.025,.975]).tolist(),
                fraction_at_least=float((sample>=observed-1e-9).mean()) if len(target) else None)


def paired(stock,target):
    days=sorted(stock.keys() & target.keys())
    base=np.array([stock[day] for day in days])
    model=np.array([target[day] for day in days])
    delta=model-base
    return dict(n=len(days),days=days,control=float(base.sum()),model=float(model.sum()),
                wins=int((delta>0).sum()),difference=float(delta.sum()),
                difference_without_three_best=float(np.sort(delta)[:-3].sum()) if len(days)>3 else None)


def run():
    report=a.ready94.load(ROOT/"result.json")
    m.check(report["code"]==version() and all(m.digest(ROOT/k)==v for k,v in report["files"].items()),
            "Changed evidence")
    raw=reconstruct()
    _,_,_,clocks,picks,drop,_,_=read()
    np.testing.assert_allclose(raw,drop,rtol=0.,atol=1e-6)
    np.testing.assert_array_equal(np.partition(raw,-4,axis=2)[:,:,-4]>=2.,clocks["simple"])
    np.testing.assert_array_equal(raw.argmax(2),picks["drop"])
    with (ROOT/"orders.csv").open(newline="") as src:
        orders=[r for r in csv.DictReader(src) if r["sample"]=="all" and r["scenario"]=="normal"]
    results={}
    for period,sl in s.PERIODS.items():
        def active(arm):
            pnl={}
            for r in orders:
                if r["period"]==period and r["arm"]==arm and r["filled"]=="True":
                    pnl[r["day"]]=pnl.get(r["day"],0.)+float(r["net"])
            stat=report["periods"][period]["scenarios"]["normal"]["arms"][arm]["all"]
            m.check(len(pnl)==stat["active_days"] and abs(sum(pnl.values())-stat["net"])<1e-7,"Daily mismatch")
            return pnl
        row={}
        for selector in ("prob","drop"):
            control=active("simple_"+selector)
            for clock in ("relative","absolute60"):
                key=clock+"_"+selector
                target=active(key)
                row[key]=subsample(control,target)
                row[key]["shared"]=paired(control,target)
        results[period]=row
        print(period,[(k,v.get("active"),v.get("random_mean"),v.get("fraction_at_least")) for k,v in row.items()])
    record=dict(code=m.digest(m.BASE/"audit118.py"),source=m.digest(ROOT/"result.json"),
                observations=int(raw.size),days=len(CALENDAR),matched=results)
    m.atomic(ROOT/"audit.json",json.dumps(record,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
