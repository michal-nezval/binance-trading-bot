"""Paired daily performance, BTC benchmarks and probability diagnostics."""
import json
import numpy as np

import account95 as q
import model95 as a
from tape95 import TEST

SPAN=28
REPEATS=5000


def annualized(net,n):
    a.m.check(n>0 and net>=-q.INITIAL,"Bad return period")
    return 100*((1+net/q.INITIAL)**(365/n)-1)


def bootstrap(primary,control):
    """Same circular day blocks for both strategies. Keep inactive days and losses."""
    x=np.asarray(primary,dtype=float)
    y=np.asarray(control,dtype=float)
    n=len(x)
    a.m.check(n>=SPAN and x.shape==y.shape==(n,) and np.isfinite([x,y]).all(),"Bad daily returns")
    rng=np.random.default_rng(9500)
    starts=rng.integers(0,n,(REPEATS,(n+SPAN-1)//SPAN))
    idx=(starts[:,:,None]+np.arange(SPAN)).reshape(REPEATS,-1)[:,:n]%n
    result={}
    for label,series in (("vs_cash",x),("vs_price",x-y)):
        sums=series[idx].sum(1)
        lo,hi=np.quantile(sums,[.025,.975])
        result[label]=dict(net=float(series.sum()),low=float(lo),high=float(hi))
    return result


def status(account):
    summary=account.summary()
    summary["annualized_pct"]=annualized(summary["net"],summary["days"])
    return summary


def benchmark():
    """Start at last known close before the test and end at the final UTC close."""
    info=a.ready94.load(a.m.OUT/"verified.json")
    a.m.check(info["sources"]==a.m.sources(),"Changed minute code")
    previous=a.m.DAYS[a.m.DAYS.index(TEST[0])-1]
    days=(previous,*TEST)
    marks=[]
    sources={}
    for month in sorted({day[:7] for day in days}):
        path=a.m.CACHE/f"BTCUSDC-{month}.npz"
        h=a.m.digest(path)
        a.m.check(info["files"][path.name]==h,"BTC series changed")
        sources[path.name]=h
        with np.load(path,allow_pickle=False) as z:
            dates=z["days"].tolist()
            vals=z["values"]
            a.m.check(z["asset"].item()=="BTC" and tuple(z["columns"])==a.m.COLUMNS,"Bad BTC data")
            for d in days:
                if d[:7]==month:
                    closes=vals[dates.index(d),:,3]
                    marks.append(closes[-1:] if d==previous else closes)
    prices=np.concatenate(marks)
    a.m.check(len(prices)==1+len(TEST)*1440 and np.isfinite(prices).all() and (prices>0).all(),
              "Missing BTC closes")
    relative=prices/prices[0]
    _,_,buy,sell=q.f.rates("normal")
    def measure(equity):
        net=float(equity[-1]-q.INITIAL)
        dd=100*float(np.max(1-equity/np.maximum.accumulate(equity)))
        return dict(net=net,return_pct=net/q.INITIAL*100,annualized_pct=annualized(net,len(TEST)),
                    drawdown_pct=dd)
    return dict(first=TEST[0],last=TEST[-1],days=len(TEST),initial=q.INITIAL,
                btc_start=float(prices[0]),btc_end=float(prices[-1]),sources=sources,
                cash=measure(np.array([q.INITIAL])),btc_price=measure(q.INITIAL*relative),
                btc_after_costs=measure(np.r_[q.INITIAL,q.INITIAL*relative*sell/buy]),
                btc_one_ticket=measure(np.r_[q.INITIAL,q.INITIAL+q.f.TICKET*(relative*sell/buy-1)]))


def calibration(rows,prob,prior,result):
    if not rows:
        return dict(observations=0,days=0,bands=[],brier=None,base_brier=None,at_least_75=None)
    p=np.asarray([r[prob] for r in rows])
    y=np.asarray([r[result]>0 for r in rows])
    base=np.asarray([r[prior] for r in rows])
    t=np.asarray([r[0] for r in rows])
    report=a.reliability(p,y,base,t)
    keep=p>=.75
    report["at_least_75"]=dict(count=int(keep.sum()),days=len(np.unique(t[keep])),
                                  realized=float(y[keep].mean()) if keep.any() else None)
    return report


def compare(accounts):
    rows={}
    passed=True
    for scenario in a.o.SCENARIOS:
        main=accounts["book",scenario,"standard"]
        ctrl=accounts["price",scenario,"standard"]
        a.m.check(tuple(main.daily)==tuple(ctrl.daily)==TEST,"Unpaired dates")
        bounds=bootstrap(list(main.daily.values()),list(ctrl.daily.values()))
        arms={}
        for variant in a.ARMS:
            reg=accounts[variant,scenario,"standard"]
            reduced=accounts[variant,scenario,"ex3"]
            diagnostic=accounts[variant,scenario,"unhalted"]
            a.m.check(tuple(reduced.daily)==tuple(diagnostic.daily)==TEST and
                      tuple(sorted(reg.daily,key=reg.daily.get,reverse=True)[:3])==reduced.excluded,
                      "Unmatched ex-three test")
            arms[variant]=dict(standard=status(reg),ex3=status(reduced),excluded=reduced.excluded,
                               unhalted=status(diagnostic),submitted=calibration(reg.orders,4,5,8),
                               reached_sales=calibration(reg.sales,5,6,7))
        primary=arms["book"]
        ok=all(primary[k]["net"]>0 and not primary[k]["halt"] and primary[k]["residual"]==0
               for k in ("standard","ex3"))
        if scenario=="normal":
            ok=ok and all(r["low"]>0 for r in bounds.values())
        passed=passed and ok
        rows[scenario]=dict(arms=arms,bounds=bounds,passed=ok)
    return dict(scenarios=rows,eligible_for_forward_test=passed,span=SPAN,repeats=REPEATS)


if __name__=="__main__":
    a.m.lower_priority()
    info=benchmark()
    a.OUT.mkdir(exist_ok=True,parents=True)
    a.m.atomic(a.OUT/"benchmark.json",json.dumps(info,indent=2))
    print({k:v for k,v in info.items() if k!="sources"})
