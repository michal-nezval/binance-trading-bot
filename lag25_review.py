"""Reconcile paper accounts and compare simultaneous returns, grouped by calendar week."""
from collections import Counter,defaultdict
from datetime import date
import csv
import json
import math
from pathlib import Path

import numpy as np

from lag25 import OUT, RULES, ROLES, CAPITAL, ASSETS, lower_priority
from minute_spot import SPLIT
from ws_minutes import FEE,LIMIT,FIRST,LAST,DAY
from market import utc
from report import atomic,save_csv

FIELDS=("move","wait","m1","m5","m30","m60")


def load(name):
    with (OUT/name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def audit(days,events,orders):
    if [utc(t)[:10] for t in range(FIRST,LAST,DAY)]!=[r["date"] for r in days]:
        raise ValueError("Incomplete calendar")
    groups=defaultdict(dict)
    for r in events:
        group=groups[r["date"],int(r["d"])]
        if r["role"] in group or r["asset"] not in ASSETS:
            raise ValueError("Invalid asset or duplicate response")
        group[r["role"]]=r
    counts=Counter()
    ready=defaultdict(lambda:30)
    for (day,d),group in sorted(groups.items()):
        if (set(group)!=set(ROLES) or len({r["asset"] for r in group.values()})!=3
                or group["btc"]["asset"]!="BTC" or d<ready[day] or d>1350
                or len({(r["side"],r["complete"],r["btc"],r["buy_share"]) for r in group.values()})!=1):
            raise ValueError("Unmatched opportunity")
        ready[day]=d+100
        counts[day]+=1
        ref=group["btc"]
        btc=float(ref["btc"])
        share=float(ref["buy_share"])
        sign=1 if ref["side"]=="up" else -1
        if sign*btc<.002 or sign*(share-.5)<.05-1e-12:
            raise ValueError("Invalid BTC impulse")
        if ref["complete"]=="1":
            slow,fast,b=map(lambda role:sign*float(group[role]["move"]),ROLES)
            if b!=sign*btc or not 0<=slow<=b-.001 or fast<b:
                raise ValueError("Bad ranking")
            if not all(math.isfinite(float(r[f])) for r in group.values() for f in FIELDS):
                raise ValueError("Missing quote")
    if sum(counts.values())!=sum(int(r["signals"]) for r in days) or any(
        counts[r["date"]]!=int(r["signals"]) or int(r["signals"])>3*int(r["used"]) for r in days):
        raise ValueError("Signal count")
    rules={r.name:r for r in RULES}
    balance=defaultdict(lambda:CAPITAL)
    last=defaultdict(lambda:0)
    for r in orders:
        key=r["side"],r["role"],r["mode"]
        day=r["date"]
        d,e,x,z=(int(r[k]) for k in ("d","entry","decision","exit"))
        matched=groups[day,d][r["role"]]
        rule=rules[r["mode"]]
        t=date.fromisoformat(day).toordinal()*1440
        if (matched["asset"]!=r["asset"] or matched["side"]!=r["side"] or t+d<last[key]
                or e!=d+rule.delay or not e<x<=e+60 or not x+rule.delay<=z<1440):
            raise ValueError("Order chronology")
        last[key]=t+z+30
        cost,out,gross,pnl=(float(r[k]) for k in ("cost","proceeds","gross","pnl"))
        before=out/((1-FEE)*(1-rule.slip))-cost/((1+FEE)*(1+rule.slip))
        if (not 10<=cost<=balance[key]*LIMIT+1e-9 or not math.isclose(out-cost,pnl,abs_tol=1e-9)
                or not math.isclose(before,gross,abs_tol=1e-9)):
            raise ValueError("Order accounting")
        balance[key]+=pnl
    return groups


def paired(pairs):
    """Bootstrap whole ISO weeks with paired quotes. Arithmetic means per signal."""
    weeks=defaultdict(list)
    for (day,_),g in pairs:
        week=date.fromisoformat(day).isocalendar()[:2]
        weeks[week].append([[float(g[role][k])*100 for k in FIELDS] for role in ROLES])
    n=np.array([len(v) for v in weeks.values()])
    if not len(n):
        return None
    values=np.array([np.sum(v,axis=0) for v in weeks.values()])
    means=values.sum(axis=0)/n.sum()
    delta=values[:,0,:]-values[:,1,:]
    weights=np.random.default_rng(2519).multinomial(len(n),np.full(len(n),1/len(n)),size=2000)
    draws=(weights@delta)/(weights@n)[:,None]
    lo,hi=np.quantile(draws,[.025,.975],axis=0)
    return dict(count=int(n.sum()),weeks=len(n),means=means.tolist(),
                diff=(means[0]-means[1]).tolist(),lo=lo.tolist(),hi=hi.tolist())


def summarize(days,groups,orders):
    result={}
    for name in ("early","check","all"):
        dates={r["date"] for r in days if r["used"]=="1" and
               (name=="all" or (r["date"][:7]<SPLIT)==(name=="early"))}
        for side in ("up","down"):
            events=[(k,g) for k,g in groups.items() if k[0] in dates and g["btc"]["side"]==side]
            stats=paired([(k,g) for k,g in events if g["btc"]["complete"]=="1"])
            rows=[]
            for mode in RULES:
                for role in ROLES:
                    sample=[r for r in orders if r["date"] in dates and r["side"]==side
                            and r["role"]==role and r["mode"]==mode.name]
                    gross=math.fsum(float(r["gross"]) for r in sample)
                    net=math.fsum(float(r["pnl"]) for r in sample)
                    rows.append(dict(mode=mode.name,role=role,trades=len(sample),
                        wins=sum(float(r["pnl"])>0 for r in sample),gross=gross,costs=gross-net,net=net,
                        thin=sum(float(r["participation"])>.01 for r in sample)))
            result[name+"_"+side]=dict(days=len(dates),signals=len(events),stats=stats,rows=rows)
    return result


def main():
    days,events,orders=map(load,("days.csv","responses.csv","orders.csv"))
    groups=audit(days,events,orders)
    results=summarize(days,groups,orders)
    save_csv(OUT/"summary.csv","sample days signals mode role trades wins gross costs net thin",
             [[key,v["days"],v["signals"],*r.values()] for key,v in results.items() for r in v["rows"]])
    save_csv(OUT/"paired.csv","sample n weeks window slow fast btc difference lower upper",
             [[key,s["count"],s["weeks"],field,*(a[i] for a in s["means"]),s["diff"][i],s["lo"][i],s["hi"][i]]
              for key,v in results.items() if (s:=v["stats"]) for i,field in enumerate(FIELDS)])
    html=Path(__file__).with_name("lag25_review.html").read_text(encoding="utf-8")
    atomic(OUT/"index.html",html.replace("__DATA__",json.dumps(results,allow_nan=False)))


if __name__=="__main__":
    lower_priority()
    main()
