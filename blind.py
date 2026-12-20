"""Replay frozen accounts 8 and 9 on eight additional markets, with BTC as regime input."""
import argparse
import csv
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

import early
from breadth import history, PERIODS
from exits import Exit, MARKETS, decode, WARM, END
from flow_screen import load_assets
from market import STEP, utc
from report import save_csv
from regime_test import ORIGIN, FIRST, LAST, entries
from risk_replay import FIELDS, replay
from rsi_size import weights
from rsi_split import compare
from shape_screen import values_at
from spot_archive import ASSETS, BLIND, DAY, CONTROL, HOLDOUT
from technical_test import signal
from trend_shape import favor_weights,select

OUT=Path("reports/blind")
ROOT=Path("data/blind_minutes")
SOURCE=dict(assets=BLIND,start=FIRST,end=LAST,root=ROOT)


def plans(a,names,btc,origin=ORIGIN,first=FIRST,last=LAST):
    states,rev,mom=entries(a,names,btc,origin,first,last)
    weekly={}
    favor={}
    trend={}
    for d,orders in sorted({**rev,**mom}.items()):
        rising=d in mom
        batch=list(weights("guarded",[(o,rising,signal(a,o,names,origin)) for o in orders]))
        if not batch:
            continue
        t=batch[0].time
        weekly[t]=batch
        favor[t]=batch
        if rising:
            trend[t]=Exit("day",hold=1440)
            metrics=values_at(a,names,names,(d-origin)//STEP)
            if metrics is not None:
                if select(metrics,"weekly")!=states[d].leaders:
                    raise ValueError("Weekly selection mismatch")
                w=favor_weights({o.pair[:-4]:o.weight for o in batch},select(metrics,"recent"))
                favor[t]=[replace(o,weight=w[o.pair[:-4]]) for o in batch]
    return {"weekly":weekly,"favor":favor},trend


def reference():
    a=history("main")
    book,trend=plans(a,ASSETS,a[3,0])
    with Path("reports/shape/main/focus/trades.csv").open(encoding="utf-8") as file:
        expected={(r["rule"],r["planned_utc"],r["pair"],int(r["trend"])):float(r["weight"])
                  for r in csv.DictReader(file) if r["rule"] in book}
    actual={(rule,utc(t),o.pair,int(t in trend)):o.weight for rule,orders in book.items()
            for t,group in orders.items() for o in group}
    if not expected or actual!=expected:
        raise ValueError("Frozen weights changed")
    print("Reference weights checked",len(expected),flush=True)
    return a[3,0]


def daily_window(order,raw):
    day=order.time//DAY*DAY
    data=[]
    for row in raw:
        start,end=int(row[0]),int(row[6])
        if start>10**15:
            if start%1000 or end%1000!=999:
                raise ValueError("Invalid archive precision")
            start,end=start//1000,end//1000
        if order.time<=start<=day+DAY-STEP:
            data.append([start,*row[1:6],end,*row[7:]])
    if data and not float(data[0][5]):
        # A leading empty minute records the previous price. Compare the
        # quarter-hour open to its first traded minute, never fill the gap.
        first=next((x for x in data[:15] if float(x[5])>0),data[0])
        if not math.isclose(float(first[1]),order.open,rel_tol=1e-8):
            raise ValueError("First traded minute and planned quarter-hour disagree")
        order=replace(order,open=float(data[0][1]))
    return decode(order,data)


def reconcile(bars,panel):
    # The single terminal minute is for liquidation accounting at 23:45.
    if len(bars)!=15*panel.shape[1]+1:
        raise ValueError("Incorrect number of minutes")
    m=np.asarray(bars[:-1]).reshape(-1,15,8)
    valid=m[:,:,6]>0
    valid[~valid.any(1),0]=True
    idx=np.arange(len(m))
    rolled=np.vstack((m[idx,valid.argmax(1),0],np.where(valid,m[:,:,1],-np.inf).max(1),
                      np.where(valid,m[:,:,2],np.inf).min(1),m[idx,14-valid[:,::-1].argmax(1),3],
                      m[:,:,4].sum(1),m[:,:,7].sum(1)))
    if not np.allclose(rolled,panel,rtol=1e-8,atol=1e-6):
        raise ValueError("Minute and quarter-hour archives differ")


def load(a,book,online):
    if online:
        ROOT.mkdir(exist_ok=True,parents=True)
        early.download([("weekly",g) for g in book.values()],**SOURCE)
    result={}
    for t,batch in book.items():
        day=t//DAY*DAY
        begin,end=(t-ORIGIN)//STEP,(day+DAY-STEP-ORIGIN)//STEP
        for o in batch:
            raw=early.archive((o.pair,day,False),**SOURCE)
            bars=daily_window(o,raw)
            try:
                reconcile(bars,a[:,BLIND.index(o.pair[:-4]),begin:end])
            except ValueError as exc:
                raise ValueError(f"{o.pair} {utc(t)} {exc}") from exc
            result[o.pair,t]=bars
    return result


def evaluate(planned,trend,bars):
    summary,ledger,daily,calendar=[],[],{},[]
    for rule,orders in planned.items():
        book=[(t,[(o,bars[o.pair,t]) for o in batch]) for t,batch in orders.items()]
        for market in MARKETS:
            for period,left,right in PERIODS:
                stats,days,decisions,trades=replay(book,trend,"stopped",market,left,right)
                summary.append([rule,market.label,period,*stats])
                if period=="full":
                    daily["available" if rule=="weekly" else rule,market.label]=days
                    ledger.extend([rule,market.label,*d,*r[1:]] for d,r in zip(decisions,trades,strict=True))
                    print(rule,market.label,stats[0],*(f"{v:+.2%}" for v in stats[3:6]),
                          "unfinished",stats[6],flush=True)
                    for year in range(2022,2027):
                        subset=[r for d,r in days.items() if d.startswith(str(year))]
                        calendar.append([rule,market.label,year,len(subset),math.prod(1+x for x in subset)-1])
                    if not math.isclose(math.prod(1+r[-1] for r in calendar[-5:])-1,stats[2],abs_tol=1e-9):
                        raise ValueError("Calendar mismatch")
    save_csv(OUT/"summary.csv","rule market period "+FIELDS,summary)
    save_csv(OUT/"trades.csv","rule market planned_utc pair trend weight after_stop entry_utc last_minute_utc "
             "qty buy_vwap basis proceeds reason residual pnl",ledger)
    save_csv(OUT/"years.csv","rule market year signal_days net",calendar)
    save_csv(OUT/"paired.csv","rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             compare(PERIODS,daily,("favor",)))


def run(online):
    if len(set(BLIND))!=8 or set(BLIND)&set(ASSETS+CONTROL+HOLDOUT):
        raise ValueError("Overlapping asset universes")
    btc=reference()
    a=load_assets(BLIND,WARM,END)
    book,trend=plans(a,BLIND,btc)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"plan.csv","rule planned_utc pair trend open capacity weight",
             ([rule,utc(t),o.pair,int(t in trend),o.open,o.capacity,o.weight] for rule,plan in book.items()
              for t,batch in plan.items() for o in batch))
    print("Required minute windows",sum(map(len,book["weekly"].values())),flush=True)
    bars=load(a,book["weekly"],online)
    evaluate(book,trend,bars)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
