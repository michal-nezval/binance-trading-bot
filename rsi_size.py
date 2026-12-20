"""Position-size attribution on frozen signals, never borrowing or reinvesting unused slots."""
import argparse
import csv
import math
from dataclasses import replace
from itertools import groupby

from exits import Exit, MARKETS, simulate
from report import save_csv
from rsi_split import OUT, dataset, compare
from spot_archive import DAY
from technicals import rsi_weight, guarded_budget

CASES=("available","half","increase","scaled","guarded")


def weights(case,items):
    if case not in CASES or not items:
        raise ValueError("Invalid sizing request")
    limit=.60/len(items)
    for order,trend,ind in items:
        if ind is None:
            continue
        # A slot may be scaled down but is never assigned to another pair.
        amount=.35 if case=="increase" and not trend else .20
        if case in ("scaled","guarded"):
            amount=rsi_weight(ind.rsi14,trend,len(items))
        if case=="half" and not ind.accept("rsi",trend):
            amount=.10
        yield replace(order,weight=min(limit,amount,order.weight if order.weight<.2 else 1.))


def groups(case,rows,bars):
    for t,batch in groupby(rows,key=lambda x:x[0].time):
        chosen=[(o,bars[o.pair,t]) for o in weights(case,list(batch))]
        if chosen:
            yield t,chosen


def run(name):
    folder=OUT/name
    with (folder/"summary.csv").open(encoding="utf-8") as file:
        check={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["rule"]=="available"}
    rows,bars,periods,overrides=dataset(name)
    results=[]
    daily={}
    for rule in CASES:
        orders=list(groups(rule,rows,bars))
        for market in MARKETS:
            for period,left,right in periods:
                subset=[g for g in orders if left<=g[0]<right]
                row,log,days=simulate(subset,Exit("time"),market,overrides=overrides,
                                      budget=guarded_budget if rule=="guarded" else None)
                row[5]=(1+row[4])**(365.2425*DAY/(right-left))-1
                if rule=="available" and not math.isclose(
                        row[4],float(check[market.label,period]["net"]),abs_tol=1e-10):
                    raise ValueError("Baseline size mismatch")
                results.append([rule,market.label,period,*row[2:]])
                if period=="full":
                    daily[rule,market.label]=days
                    if market.label=="normal":
                        save_csv(folder/f"size_{rule}.csv",
                                 "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",log)
                    print(name,rule,market.label,row[2],*(f"{x:+.2%}" for x in row[5:8]),row[8],flush=True)
    save_csv(folder/"sizes.csv","rule market period trades days net cagr minute_dd ex3 unfinished",results)
    save_csv(folder/"size_paired.csv",
             "rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             compare(periods,daily,CASES[1:]))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("names",nargs="+",choices=("main","early","2021","top"))
    for name in parser.parse_args().names:
        run(name)
