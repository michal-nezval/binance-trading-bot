"""Verify first signals and fills independently and measure activity at high prior range."""
import csv
import math
from collections import defaultdict

import numpy as np

from breadth_break import ASSETS,BTC,OUT,START,END,SPLIT,DAY,EXCLUDED,read,months,stamp,utc,save_csv


def ledger(name):
    with (OUT/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def check(condition):
    if not condition:
        raise ValueError("Breakout replay inconsistency")


def first(bars):
    """Direct minute slices. The 60 minutes exclude the complete signal candle."""
    picked={}
    for d in range(65,1225,5):
        btc=bars[BTC]
        high=btc[d-65:d-5,1].max()
        if btc[d-1,3]<=high:
            continue
        x=bars[:,d-65:d,5:7].reshape(8,13,5,2).sum(axis=2)
        volume,count=(x[:,-1]>x[:,:12].max(axis=1)).sum(axis=0)
        spread=high/btc[d-65:d-5,2].min()-1
        for rule,ok in (("price",True),("trades",count>=5),("turnover",volume>=5)):
            if ok:
                picked.setdefault(rule,(d,count,volume,spread))
        if len(picked)==3:
            break
    return picked


def run():
    orders=ledger("trades.csv")
    pending={(r["day_utc"],r["rule"],r["fill"]):r for r in orders}
    check(len(pending)==len(orders))
    days=ledger("days.csv")
    cash=defaultdict(lambda:10000.)
    totals=defaultdict(list)
    sample=[]
    for month in months(START,END):
        if month==SPLIT:
            cash.clear()
        panel=np.stack([read(a,month) for a in ASSETS]).reshape(8,-1,1440,8)
        for j in range(panel.shape[1]):
            t=stamp(month+"-01")+j*DAY
            if t in EXCLUDED:
                continue
            day=utc(t)[:10]
            bars=panel[:,j]
            btc=bars[BTC]
            for rule,(d,count,vol,spread) in first(bars).items():
                for fill,delay,slip in (("normal",1,.0005),("stress",1,.002),("late",3,.0005)):
                    k=rule,fill
                    r=pending.pop((day,*k))
                    check((d,count,vol)==tuple(int(r[c]) for c in ("signal_min","trade_count_breadth","turnover_breadth")))
                    entry=d+delay
                    price=btc[entry,0]
                    hit=next((i for i in range(entry,entry+210)
                              if btc[i,2]<=.98*price and btc[i,5]>0),None)
                    dec=entry+210 if hit is None else hit+1
                    sale=next(i for i in range(dec+delay,1440) if btc[i,5]>0)
                    check((entry,dec,sale)==tuple(int(r[c]) for c in ("entry_min","decision_min","exit_min")))
                    check(r["reason"]==("stop" if hit is not None else "time"))
                    cost=min(cash[k]/80,btc[entry-1,5]/100)
                    ratio=btc[sale,0]/price
                    ret=ratio*(1-slip)/(1+slip)*999/1001-1
                    pnl=cost*ret
                    check(abs(cost-float(r["cost"]))<1e-8 and abs(pnl-float(r["net"]))<1e-8)
                    cash[k]+=pnl
                    window="early" if month<SPLIT else "recent"
                    totals[(*k,window)].append(pnl)
                    if rule=="trades":
                        sample.append([day,window,fill,spread,ratio-1,ret,btc[entry-1,5]])
        if month.endswith("-12"):
            print(month,flush=True)
    check(not pending)
    out=[]
    for r in ledger("summary.csv"):
        k=rule,fill,window=r["rule"],r["fill"],r["window"]
        rows=totals.pop(k)
        check(len(rows)==int(r["trades"]) and abs(math.fsum(rows)-float(r["net"]))<1e-7)
        if rule!="trades":
            continue
        # Same first signal of the day. Do not retry if the preceding range is too narrow.
        eligible={d:(ret,v) for d,w,f,x,_,ret,v in sample if w==window and f==fill and x>=.015}
        sessions={r["day_utc"]:0. for r in days if r["rule"]==rule and r["fill"]==fill
                  and (r["day_utc"][:7]<SPLIT)==(window=="early")}
        balance=10000.
        weeks=defaultdict(list)
        for day in sessions:
            if day in eligible:
                ret,v=eligible[day]
                check(balance/80<v/100)
                sessions[day]=balance/80*ret
                balance+=sessions[day]
            weeks[(stamp(day)//DAY-4)//7].append(sessions[day])
        complete=[w for w in weeks.values() if len(w)==7]
        check(len(complete)==int(r["weeks"]))
        out.append([window,fill,len(rows),len(eligible),sum(x>0 for x in sessions.values()),len(complete),
                    sum(any(w) for w in complete),sum(sum(w)>0 for w in complete),balance-10000])
    check(not totals)
    print("Verified",len(orders),"fills across all scenarios")
    save_csv(OUT/"range.csv","window fill verified_count trades wins weeks active positive net",out)
    save_csv(OUT/"moves.csv","day_utc window fill prior_range gross_return net_return prior_turnover",sample)


if __name__=="__main__":
    run()
