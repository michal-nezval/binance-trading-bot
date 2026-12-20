"""Compare matched supplemental opportunities on sampled books. No live DB access."""
import csv
import math
import sqlite3
from contextlib import closing

import numpy as np

import book_dynamics as bd
from dynamic_archive import horizons,resets,slots,MINUTE
from dynamic_books import books,observed,OFFSETS
from dynamic_hour import OUT
from daily_frequency import extra_orders,window
from exits import Exit,MARKETS,fill
from liquidity import BUFFER,FEE,settle,sweep
from market import STEP,stamp,utc
from report import save_csv
from rotation_data import panel,POOL,ORIGIN


def signals():
    with (OUT/"gates.csv").open(encoding="utf-8") as file:
        rows=list(csv.DictReader(file))
    result={(r["day"],r["pair"],int(r["offset"])):r for r in rows}
    if len(result)!=len(rows) or any(r["status"] not in ("pass","weak") for r in rows):
        raise ValueError("Invalid history")
    return result


def simulate(db,day,pair,series,quarters,minutes,cap):
    a=pair[:-4]
    open_time=stamp(day)
    control=dict(cash=10000.,positions={})
    dynamic=dict(cash=10000.,positions={})
    pre=[]
    ledger=[[],[]]
    armed=False
    gate=None
    for snap in series:
        t=snap.time
        i=(t-open_time)//MINUTE
        if i<15:
            pre.append(observed(snap))
            continue
        if i==15:
            gate=bd.classify(pre,open_time+STEP,snap)
            if gate not in ("pass","weak"):
                raise ValueError("Unverified book")
            armed=gate=="pass"
        snap.volume=quarters[4,i//15-1]
        for index,state in enumerate((control,dynamic)):
            if index and not armed:
                continue
            pos=state["positions"].get(a)
            # Use only lows of complete minutes after the entry minute.
            stop=[a] if pos and i>16 and minutes[i-16,2]<=pos["stop"] else []
            events=settle(state,{a:snap},[a] if i==15 else [],t,stop,
                          staged=True,early=True,limits={a:cap},rsi_values={a:50.},
                          evening=True,small_evening=True,midnight=True)
            if index:
                bd.review(db,state,{a:snap},t,sweep,(1-BUFFER)*(1-FEE))
            ledger[index].extend([t,*e] for e in events)
        if not control["positions"] and not dynamic["positions"]:
            break
    if not ledger[0] or control["positions"] or dynamic["positions"]:
        raise ValueError("Incomplete sale: "+day)
    output=[gate]
    for state,events in zip((control,dynamic),ledger):
        paid=math.fsum(r[4] for r in events if r[2]=="BUY")
        gain=state["cash"]-10000
        if abs(math.fsum(r[5] or 0. for r in events)-gain)>1e-8:
            raise ValueError("Ledger mismatch")
        output.extend([paid,utc(events[-1][0]) if paid else "",events[-1][-1] if events else "filtered",gain])
    return output,ledger


def run():
    data=panel()
    extra={utc(o.time)[:10]:o for o in extra_orders(data,"laggard",slot=0)}
    matched=set(slots())
    spans=dict(horizons())
    gates=signals()
    samples,events,hybrid=[],[],[]
    for day,pair,primary in resets():
        o=extra[day]
        if primary or o.pair!=pair:
            raise ValueError("Unexpected signal")
        bars=window(o,data)
        k=(stamp(day)-ORIGIN)//STEP
        q=data[:,POOL.index(pair[:-4]),k:k+96]
        cap=float(.01*np.quantile(data[4,POOL.index(pair[:-4]),k-96:k],.25))
        flag=int((day,pair) in matched)
        for offset in OFFSETS:
            rec=gates[day,pair,offset]
            mid=(float(rec["bid15"])+float(rec["ask15"]))/2
            if not bars[0,2]*.998 <= mid <= bars[0,1]*1.002:
                raise ValueError("Book does not agree with Binance minute: "+day)
            for mode in MARKETS[:2]:
                values=[]
                for review in (False,True):
                    policy=Exit("extra",hold=1440,lead=30,target=.006,review_loss=review)
                    _,r=fill(bars,125.,o.capacity,policy,mode)
                    if r[-1] or r[1]<=0:
                        raise ValueError("Unfilled order")
                    values.append(r[3]-r[1])
                hybrid.append([day,pair,flag,offset,mode.label,rec["status"],*values,
                               values[1] if rec["status"]=="pass" else 0.])
        if not flag and gates[day,pair,10]["status"]!="pass":
            continue
        span=spans.get((day,pair),1439)
        offsets=OFFSETS if flag else (10,)
        times=[stamp(day)+i*MINUTE+s*1000 for i in range(12,span) for s in sorted(offsets)]
        streams={s:[] for s in offsets}
        for snap in books(day,pair,span,times):
            streams[snap.time//1000%60].append(snap)
        for offset in offsets:
            with closing(sqlite3.connect(":memory:")) as db:
                result,ledger=simulate(db,day,pair,streams[offset],q,bars,cap)
            if result[0]!=gates[day,pair,offset]["status"]:
                raise ValueError("Archive prefix mismatch")
            samples.append([day,pair,flag,offset,*result])
            for n,account in enumerate((20,22)):
                events.extend([day,offset,account,*e] for e in ledger[n])
        print(day,pair,samples[-len(offsets)][4:],flush=True)
    save_csv(OUT/"books.csv","day pair matched offset status paid20 end20 reason20 net20 paid22 end22 reason22 net22",samples)
    save_csv(OUT/"book-events.csv","day offset account ms asset side quantity value pnl reason",events)
    save_csv(OUT/"monthly.csv","day pair matched offset market status net20 hour_only net22",hybrid)


if __name__=="__main__":
    run()
