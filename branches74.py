"""Paired counterfactual day endings. Each branch differs only at one decision."""
from pathlib import Path
from collections import defaultdict
import json
import numpy as np
from cache74 import OUT,INDEX,SPEC,load,UP,CONTROL
from confirm72 import (ASSETS,DATES,PLAN,Account,compare,check,read,save_csv,lower_priority,
                       digest,atomic,utc,stamp,purchase,immediate,barrier,rates,TRADE,intervals)


def eligible(p,cache,method,scenario):
    if method not in ("market","up"):
        raise ValueError("Invalid baseline")
    keep = np.zeros_like(p)
    times = {}
    for d,i in np.argwhere(p.max(2)>0):
        i = int(i)
        a = int(p[d,i].argmax())
        when = 15*i
        if method=="up":
            prior,raw,_ = cache[int(DATES[d]),a]
            side,when = barrier(prior,raw,15*i,rates(scenario)[0])
            if side!="up":
                continue
        keep[d,i,a] = p[d,i,a]
        times[d,i] = when
    return keep,times


def fill(cache,day,method,a,i,budget,scenario):
    info = cache[day,a]
    if method=="market":
        result = immediate(info,i,budget,scenario,method)
        return result[0] if result is not None else None
    side,_,result = purchase(info,i,budget,scenario)
    check(side=="up","Did not observe a rise")
    return result


def step(acc,day,scores,cache,method,states=None):
    def place(_,a,i,budget,scenario,mark):
        if states is not None:
            states[i] = (len(acc.trades),acc.cash,acc.peak,acc.dd)
        return fill(cache,day,method,a,i,budget,scenario)
    acc.day(day,scores,None,order=place)


def suffix(day,scores,cache,method,scenario,i,cash,peak,dd):
    a = Account("USDC",scenario)
    a.cash,a.peak,a.dd = cash,peak,dd
    future = scores.copy()
    future[:i] = 0.
    step(a,day,future,cache,method)
    return a


def paired(day,scores,cache,method,scenario,i,state):
    return tuple(suffix(day,scores,cache,method,scenario,j,*state) for j in (i,i+1))


def compare_orders(actual,expected):
    for trade,row in zip(actual,expected,strict=True):
        for field,v in zip(TRADE.split(),trade,strict=True):
            if isinstance(v,str):
                check(v==row[field],"Changed parent trade")
            else:
                compare(v,row[field])


def evaluate(p,cache,method,s):
    signals,times = eligible(p,cache,method,s)
    account = Account("USDC",s)
    results = []
    for d,day in enumerate(DATES):
        day = int(day)
        scores = signals[d]
        states = {}
        step(account,day,scores,cache,method,states)
        for i in np.flatnonzero(scores.max(1)>0):
            i = int(i)
            a = int(scores[i].argmax())
            decision = utc(day+i*900000)
            experiments = [("flat",None,10000.,10000.,0.)]
            if i in states:
                experiments.append(("actual",*states[i]))
            for mode,j,cash,peak,dd in experiments:
                buy,wait = paired(day,scores,cache,method,s,i,(cash,peak,dd))
                if mode=="actual":
                    check(buy.trades==account.trades[j:] and buy.halt==account.halt,"Divergent continuation")
                    for x,y in ((buy.cash,account.cash),(buy.peak,account.peak),(buy.dd,account.dd)):
                        compare(x,y)
                ordered = bool(buy.trades and buy.trades[0][2]==decision)
                single = buy.trades[0][-1] if ordered else 0.
                delta = buy.cash-wait.cash
                if not ordered:
                    compare(delta,0.)
                begin = wait.trades[0][2] if wait.trades else ""
                displaced = sum(t[2]<=buy.trades[0][4] for t in wait.trades) if ordered else 0
                results.append([method,s,mode,decision,ASSETS[a],utc(day+times[d,i]*60000),scores[i,a],
                                cash,peak,dd,int(ordered),single,buy.cash-cash,wait.cash-cash,delta,delta-single,
                                len(buy.trades),len(wait.trades),begin,displaced,buy.halt,wait.halt])
    where = CONTROL if method=="market" else UP
    select = lambda r:r["method"]==method and r["scenario"]==s
    compare_orders(account.trades,[r for r in read("trades.csv",where) if select(r)])
    base, = [r for r in read("simulation.csv",where) if select(r)]
    compare(account.cash-PLAN["initial_cash"],base["net"])
    compare(account.dd*100,base["dd_pct"])
    return results


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    p,cache = load()
    rows,summary = [],[]
    for method in ("market","up"):
        for s in PLAN["scenarios"]:
            group = evaluate(p,cache,method,s)
            rows.extend(group)
            for mode in ("flat","actual"):
                part = [r for r in group if r[2]==mode]
                valid = [r for r in part if r[10]]
                row = [method,s,mode,len(part),len({r[3][:10] for r in valid}),len(valid),
                       sum(r[11]>0 for r in valid),sum(r[14]>1e-8 for r in valid),
                       sum(r[14]<-1e-8 for r in valid),sum(r[19]>0 for r in valid),
                       sum(r[11]>0 and r[14]<-1e-8 for r in valid),
                       sum(r[11]<0 and r[14]>1e-8 for r in valid),
                       sum(bool(r[20] or r[21]) for r in part)]
                summary.append(row)
                print(*row,flush=True)
    save_csv(OUT/"branches.csv","method scenario mode decision asset observed forecast_bp cash peak dd filled single take_net wait_net advantage continuation take_count wait_count next_entry displaced take_halt wait_halt",rows)
    save_csv(OUT/"summary.csv","method scenario mode signals days filled profitable take_better wait_better displaced wins_better_skipped losses_blocking_worse halted",summary)
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,code=digest(Path(__file__)),manifest=digest(INDEX),
           branches=digest(OUT/"branches.csv"),summary=digest(OUT/"summary.csv"),reproduced=6),indent=2))


if __name__=="__main__":
    main()
