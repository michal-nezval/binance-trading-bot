"""Replay changed midnight picks on and off the original six-day schedule."""
import csv
import math
from collections import defaultdict
from dataclasses import replace

from book_stress import engine,profile
from engine import CAPITAL
from exits import MARKETS
from market import utc
from midnight_choice import OUT,cases,orders
from report import save_csv
from technicals import guarded_budget


def original_dates():
    planned=defaultdict(set)
    with (OUT/"trades.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["rule"]=="original" and r["extra"]=="1":
                planned[r["period"],r["market"]].add(r["day"])
    return planned


def isolated(executor,mode,policy,bars,o):
    order=replace(o,weight=.0125)
    _,(r,),_=executor([(o.time,[(order,bars[o.pair,o.time])])],policy,mode,
                       capital=CAPITAL,budget=guarded_budget,record=None)
    if r[8] or r[5]>CAPITAL*.0125+1e-8:
        raise ValueError("Unsettled isolated trade")
    return [o.pair,r[5],r[7],r[-1]]


def stats(rows):
    diff=[r[-1] for r in rows]
    return [len(rows),sum(r[5]>0 and r[9]>0 for r in rows),sum(x>1e-8 for x in diff),
            sum(x< -1e-8 for x in diff),math.fsum(r[7] for r in rows),math.fsum(r[11] for r in rows),
            math.fsum(diff),math.fsum(sorted(diff)[:-3]) if len(rows)>3 else None]


def run():
    scheduled=original_dates()
    params=profile()
    rows,results=[],[]
    for label,left,right,plan,trend,bars,signals in cases(False):
        if label=="december":
            break
        for mode in MARKETS[:2]:
            book="stress" if label!="2021" and mode.label=="thin" else "original"
            executor=engine(book,params,{},trend,[])
            dates=scheduled[label,mode.label]
            if not dates:
                raise ValueError("Reference dates unavailable")
            changed=[]
            for group in plan:
                t,_,policy=group[0]
                if not policy or not left<=t<right:
                    continue
                d=utc(t)[:10]
                inputs,vol,op=signals[t]
                a,b=(next(orders(t,inputs,key,vol,op)) for key in ("original","pullback"))
                if a.pair==b.pair:
                    continue
                before,after=(isolated(executor,mode,policy,bars,o) for o in (a,b))
                changed.append([label,mode.label,d,int(d in dates),*before,*after,after[-1]-before[-1]])
            rows.extend(changed)
            for on in (1,0):
                result=stats([r for r in changed if r[3]==on])
                results.append([label,mode.label,on,*result])
                print(label,mode.label,on,result,flush=True)
    save_csv(OUT/"switches.csv","period market day scheduled original old_paid old_reason old_pnl "
             "alternative paid reason pnl delta",rows)
    save_csv(OUT/"switch_summary.csv","period market scheduled changed both better worse old_pnl pnl "
             "delta ex3",results)


if __name__=="__main__":
    run()
