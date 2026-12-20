"""Minute approximation of a rebound. Trade flow is not standing book depth."""
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from market import stamp,utc
from minute_spot import read,START,END,MINUTE,EXCLUDED
from report import save_csv
from spot_archive import ASSETS,DAY,months
from ws_paper import CAPITAL,LIMIT,FEE,BUFFER

OUT=Path("reports/websocket/minutes")
FIRST=stamp(START+"-01")
LAST=stamp(END+"-01")
N=1440
WEEK=7*DAY
MONDAY=stamp("1970-01-05")


@dataclass(frozen=True)
class Rule:
    name:str
    flow:bool=False
    slip:float=BUFFER
    delay:int=1


RULES=(Rule("price"),Rule("flow",True),Rule("price_stress",False,.002),
       Rule("flow_stress",True,.002),Rule("price_late",False,BUFFER,3),Rule("flow_late",True,BUFFER,3))


def signals(data):
    """Return minute *indices* of completed signal candles. Reset history at midnight UTC."""
    high,low,close,volume,taker=data[...,1],data[...,2],data[...,3],data[...,5],data[...,7]
    h=sliding_window_view(high,15,axis=1)[...,:12].max(axis=-1)
    l=sliding_window_view(low,3,axis=1)[:,12:].min(axis=-1)
    valid=sliding_window_view(volume>0,15,axis=1).all(axis=-1)
    jump=close[:,14:]/l-1
    prior=close[:,13:-1]
    valid&=(1-l/h>=.008)&(jump>=.0015)&(jump<=.006)&(close[:,14:]>prior)
    # Signal time is the end of the bar. No new decisions at or after 22:55.
    valid[:,22*60+55-1-14:]=False
    price=np.zeros_like(volume,dtype=bool)
    price[:,14:]=valid
    return price,price&(taker>=.55*volume)


def simulate(bars,events,rule,cash,eligible,*,sizing=None):
    """One position and up to three buys across all assets. Times in minutes from UTC midnight."""
    orders=[]
    buy=(1+FEE)*(1+rule.slip)
    sell=(1-FEE)*(1-rule.slip)
    for i,a in events:
        if i+1<eligible:
            continue
        book=bars[a]
        entry=i+1+rule.delay
        eligible=entry+1
        # A fill uses the first trade after the delay. Cap notional by known past turnover.
        fraction=LIMIT if sizing is None else sizing(i,a)
        if not 0<=fraction<=LIMIT:
            raise ValueError("Invalid cash limit")
        cost=min(cash*fraction,.01*book[entry-1,5]*buy)
        if not math.isfinite(cost) or cost<10*buy or not book[entry,5]>0:
            continue
        price=book[entry,0]
        qty=cost/buy/price
        limit=min(entry+60,N-5)
        if limit+rule.delay>=N:
            raise ValueError("Insufficient time to exit")
        window=book[entry:limit]
        active=window[:,5]>0
        stop=(window[:,2]<=price*.992)&active
        take=(window[:,3]*qty*sell>=cost*1.015)&active
        hit=np.flatnonzero(stop|take)
        if len(hit):
            decision=entry+int(hit[0])+1
            reason="stop" if stop[hit[0]] else "target"
        else:
            decision=limit
            reason="time"
        exit_at=decision+rule.delay
        while exit_at<N and not book[exit_at,5]>0:
            exit_at+=1
        if exit_at==N:
            raise ValueError("No verifiable exit")
        proceeds=qty*book[exit_at,0]*sell
        gross=proceeds/sell-cost/buy
        pnl=proceeds-cost
        cash+=pnl
        eligible=exit_at+30
        participation=max(cost/buy/book[entry,5],proceeds/sell/book[exit_at,5])
        orders.append([ASSETS[a],i+1,entry,decision,exit_at,reason,cost,proceeds,gross,pnl,participation])
        if len(orders)==3:
            break
    return orders,cash,eligible


def calendar(rows):
    by_day={r[0]:r for r in rows}
    out=[]
    for monday in sorted({d-(d-MONDAY)%WEEK for d in by_day}):
        days=[by_day.get(monday+i*DAY) for i in range(7)]
        if any(d is None for d in days):
            continue
        out.append([monday,sum(d[1]>0 for d in days),sum(d[2]>0 for d in days),
                    sum(d[2] for d in days),sum(d[3] for d in days),sum(d[4] for d in days)])
    return out


def panel(month):
    arrays=[read(a,month).reshape(-1,N,8) for a in ASSETS]
    flags=[signals(x) for x in arrays]
    for day in range(len(arrays[0])):
        t=stamp(month+"-01")+day*DAY
        if t in EXCLUDED:
            continue
        events=[sorted((int(i),a) for a,f in enumerate(flags) for i in np.flatnonzero(f[k][day]))
                for k in (0,1)]
        yield t,[x[day] for x in arrays],events


def summarize(daily,trades):
    sums=[]
    weeks=[]
    for rule in RULES:
        name=rule.name
        entries=daily[name]
        weekly=calendar(entries)
        weeks.extend([[name,utc(t)[:10],*rest] for t,*rest in weekly])
        for label,start,end in (("all",FIRST,LAST),*((str(y),stamp(f"{y}-01-01"),stamp(f"{y+1}-01-01"))
                                                    for y in range(2022,2027))):
            part=[r for r in entries if start<=r[0]<end]
            matched=[r for r in weekly if start<=r[0] and r[0]+WEEK<=end]
            orders=[r for r in trades if r[0]==name and start<=r[1]<end]
            gross=math.fsum(r[-3] for r in orders)
            net=math.fsum(r[-2] for r in orders)
            if not math.isclose(net,math.fsum(r[4] for r in part),abs_tol=1e-7):
                raise ValueError("Does not reconcile")
            sums.append([name,label,len(part),sum(r[1]>0 for r in part),sum(r[2]>0 for r in part),
                         sum(r[4]>0 for r in part),len(matched),sum(r[3]>0 for r in matched),
                         sum(r[5]>0 for r in matched),len(orders),sum(r[-2]>0 for r in orders),
                         gross,gross-net,net,sum(r[-1]>.01 for r in orders)])
            if label=="all":
                print(sums[-1],flush=True)
    return weeks,sums


def run():
    cash={r.name:CAPITAL for r in RULES}
    ready={r.name:FIRST for r in RULES}
    daily={r.name:[] for r in RULES}
    trades=[]
    for m in months(START,END):
        for t,bars,opportunities in panel(m):
            for rule in RULES:
                name=rule.name
                events=opportunities[int(rule.flow)]
                previous=cash[name]
                orders,cash[name],until=simulate(bars,events,rule,previous,(ready[name]-t)//MINUTE)
                ready[name]=t+until*MINUTE
                trades.extend([[name,t,*row] for row in orders])
                daily[name].append([t,len(events),len(orders),sum(r[-2]>0 for r in orders),cash[name]-previous])
        if m.endswith("-12") or m=="2026-11":
            print(m,len(trades),flush=True)
    for name in daily:
        if len(daily[name])!=(LAST-FIRST)//DAY-sum(FIRST<=t<LAST for t in EXCLUDED):
            raise ValueError("Unexpected coverage")
    weekly,sums=summarize(daily,trades)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"summary.csv","rule period days opportunity_days traded_days profitable_days weeks traded_weeks "
             "profitable_weeks trades wins gross_usdt costs_usdt net_usdt over_one_percent",sums)
    save_csv(OUT/"weeks.csv","rule monday_utc opportunity_days traded_days trades wins net_usdt",weekly)
    save_csv(OUT/"days.csv","rule day_utc observations trades wins net_usdt",
             ([name,utc(t)[:10],*row] for name,rows in daily.items() for t,*row in rows))
    save_csv(OUT/"trades.csv","rule day_utc asset signal_min entry_min decision_min exit_min reason cost proceeds "
             "gross_usdt net_usdt max_participation",([name,utc(t)[:10],*row] for name,t,*row in trades))


if __name__=="__main__":
    run()
