"""Reprice accepted endpoint entries on real L2 snapshots with the live settlement code."""
import argparse
import csv
import math
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import numpy as np

from book_dynamics import review,MINUTE
from daily_frequency import extra_orders,window
from dynamic_archive import download,path
from dynamic_books import books,observed
from dynamic_endpoints import OUT,gates
from dynamic_results import read
from liquidity import settle,sweep,BUFFER,FEE
from market import STEP,stamp,utc
from report import save_csv
from rotation_data import panel,POOL,ORIGIN


def accepted():
    with (OUT/"gates.csv").open(encoding="utf-8-sig") as file:
        rows=[r for r in csv.DictReader(file) if r["clock"]=="10" and r["relaxed"]=="1"]
    if len(rows)!=13 or len({r["day"] for r in rows})!=13:
        raise ValueError("Unexpected entry set")
    return rows


def span(day,pair):
    return 1439 if day=="2023-01-01" or path(day,pair,1439).exists() else 125


def execute(day,pair,stream,quarters,minutes,cap):
    start=stamp(day)
    a=pair[:-4]
    pre=[]
    state=dict(cash=10000.,positions={})
    seq=0
    records=[]
    with closing(sqlite3.connect(":memory:")) as db:
        for s in stream:
            i=(s.time-start)//MINUTE
            if s.asset!=a or s.update_id<=seq or s.time!=start+i*MINUTE+10000:
                raise ValueError("Unexpected book")
            seq=s.update_id
            if i<15:
                pre.append(observed(s))
                continue
            if i==15 and not gates(pre,start+STEP,s)[1]:
                raise ValueError("Signal changed")
            s.volume=quarters[4,i//15-1]
            pos=state["positions"].get(a)
            stops=[a] if pos and i>16 and minutes[i-16,2]<=pos["stop"] else []
            events=settle(state,{a:s},[a] if i==15 else [],s.time,stops,
                          staged=True,early=True,limits={a:cap},rsi_values={a:50.},
                          evening=True,small_evening=True,midnight=True)
            review(db,state,{a:s},s.time,sweep,(1-BUFFER)*(1-FEE))
            for asset,side,qty,value,pnl,reason in events:
                records.append([day,asset,s.time,s.update_id,side,qty,value,pnl,reason])
            if not state["positions"]:
                break
    if state["positions"] or not records or records[0][4]!="BUY":
        raise ValueError(f"{day} {pair} cannot verify complete trade")
    buy,*sales=records
    if (not sales or any(s[4]!="SELL" or s[2]<=buy[2] for s in sales)
            or abs(math.fsum(s[5] for s in sales)-buy[5])>1e-10 or not 0<buy[6]<=125.000001):
        raise ValueError("Unreconciled quantity or budget")
    net=math.fsum(s[6] for s in sales)-buy[6]
    if abs(net-(state["cash"]-10000))>1e-7 or abs(net-math.fsum(s[7] for s in sales))>1e-7:
        raise ValueError("Unreconciled proceeds")
    return [buy[6],utc(sales[-1][2]),sales[-1][8],net],records


def run():
    data=panel()
    extra={utc(o.time)[:10]:o for o in extra_orders(data,"laggard",slot=0)}
    with (OUT/"trades.csv").open(encoding="utf-8-sig") as src:
        prior={r["day"]:float(r["net_usdt"]) for r in csv.DictReader(src)
               if r["market"]=="normal" and r["clock"]=="10" and r["rule"]=="relaxed" and r["accepted"]=="1"}
    ref={r["day"]:float(r["net22"]) for r in read("books") if r["offset"]=="10" and r["status"]=="pass"}
    result,events=[],[]
    for r in accepted():
        day,pair=r["day"],r["pair"]
        o=extra[day]
        if o.pair!=pair:
            raise ValueError("Different entry")
        k=(stamp(day)-ORIGIN)//STEP
        series=data[:,POOL.index(pair[:-4])]
        cap=float(.01*np.quantile(series[4,k-96:k],.25))
        n=span(day,pair)
        times=[stamp(day)+i*MINUTE+10000 for i in range(12,n)]
        fill,rows=execute(day,pair,books(day,pair,n,times),series[:,k:k+96],window(o,data),cap)
        if day in ref and abs(fill[-1]-ref[day])>1e-8:
            raise ValueError("Mismatch with original full-depth replay")
        events.extend(rows)
        result.append([day,pair,*fill,prior[day],fill[-1]-prior[day]])
        print(day,round(fill[-1],4),fill[1],flush=True)
    if set(prior)!={r[0] for r in result}:
        raise ValueError("Missing signal")
    save_csv(OUT/"books.csv","day pair paid end_utc reason net_book net_minute difference",result)
    save_csv(OUT/"book_events.csv","day asset ms seq side quantity value pnl reason",events)
    print(len(result),sum(r[5]>0 for r in result),math.fsum(r[5] for r in result),math.fsum(prior.values()))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    if parser.parse_args().download:
        keys=[(r["day"],r["pair"]) for r in accepted()]
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(download,keys,[span(*key) for key in keys]))
    else:
        run()
