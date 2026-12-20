"""Replay RSI separately on momentum and reversal signals at unchanged risk."""
import argparse
import csv
import math
from itertools import groupby
from pathlib import Path

import numpy as np

from breadth import history
from exit_sensitivity import resample, sensitivity
from exits import BASKETS, Exit, MARKETS, simulate
from market import utc
from report import save_csv
from spot_archive import DAY, months
from technical_test import inputs, OUT as PRIOR

OUT=Path("reports/rsi")
RULES=("original","available","reversal","trend","both")


def accept(rule,trend,ind):
    if rule not in RULES:
        raise ValueError(rule)
    if rule=="original":
        return True
    if ind is None:
        return False
    if rule=="both" or rule==("trend" if trend else "reversal"):
        return ind.accept("rsi",trend)
    return True


def build(rows,bars,rule):
    orders=[o for o,t,ind in rows if accept(rule,t,ind)]
    return [(t,[(o,bars[o.pair,o.time]) for o in group])
            for t,group in groupby(orders,key=lambda o:o.time)]


def compare(periods,daily,rules=RULES[2:]):
    _,left,right=periods[-1]
    start,end=utc(left)[:7],utc(right)[:7]
    idx=resample(len(list(months(start,end))))
    for market in MARKETS:
        a=daily["available",market.label]
        for rule in rules:
            b=daily[rule,market.label]
            dates=sorted(set(a)|set(b))
            yield [rule,market.label,*sensitivity(
                {d:a.get(d,0.) for d in dates},{d:b.get(d,0.) for d in dates},idx,
                start=start,end=end,days=(right-left)//DAY)]


def dataset(name):
    if name=="2021":
        from rsi_2021 import prepare
        rows,bars,periods=prepare()
    else:
        panel=None if name=="early" else np.concatenate([history(n) for n in BASKETS],axis=1)
        rows,bars,periods,_=inputs(name,panel)
    overrides={o.time:Exit("day",hold=1440) for o,trend,_ in rows if trend}
    return rows,bars,periods,overrides


def run(name):
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    rows,bars,periods,overrides=dataset(name)
    if name!="2021":
        with (PRIOR/name/"minute.csv").open(encoding="utf-8") as file:
            expected={(r["rule"],r["market"],r["period"]):r for r in csv.DictReader(file)}
    details=[]
    daily={}
    effects=[]
    for rule in RULES:
        groups=build(rows,bars,rule)
        for market in MARKETS:
            for period,left,right in periods:
                subset=[g for g in groups if left<=g[0]<right]
                row,trades,days=simulate(subset,Exit("time"),market,overrides=overrides)
                row[5]=(1+row[4])**(365.2425*DAY/(right-left))-1
                if name!="2021" and rule in ("original","both"):
                    baseline="original" if rule=="original" else "rsi"
                    check=expected[baseline,market.label,period]
                    for k,x in (("net",row[4]),("trades",row[2]),("minute_dd",row[6])):
                        if not math.isclose(x,float(check[k]),abs_tol=1e-10):
                            raise ValueError(f"{name} {rule} {market.label} {period}: {k}")
                details.append([rule,market.label,period,*row[2:]])
                if period=="full":
                    daily[rule,market.label]=days
                    if market.label=="normal":
                        save_csv(folder/f"{rule}.csv",
                                 "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",trades)
                    print(name,rule,market.label,row[2],*(f"{x:+.2%}" for x in row[5:8]),flush=True)
            if rule=="original":
                # Attribute passed/rejected trades on the original account's
                # actual position sizes. Do not mix in compounding effects.
                for (o,trend,ind),log in zip(rows,trades,strict=True):
                    if o.pair!=log[0]:
                        raise ValueError("Trade alignment failed")
                    effects.append([market.label,log[1],o.pair,"trend" if trend else "reversal",
                                    ind.rsi14 if ind else "",int(accept("both",trend,ind)) if ind else "",
                                    log[5],log[7],log[-1]])
    save_csv(folder/"attribution.csv","market entry_utc pair kind rsi14 passed cost exit pnl",effects)
    save_csv(folder/"summary.csv","rule market period trades days net cagr minute_dd ex3 unfinished",details)
    save_csv(folder/"paired.csv",
             "rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",compare(periods,daily))
    save_csv(folder/"daily.csv","rule market day return",
             ([rule,market,d,v] for (rule,market),days in daily.items() for d,v in days.items()))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("name",choices=("main","top","early","all"))
    name=parser.parse_args().name
    for panel in (("main","top","early") if name=="all" else (name,)):
        run(panel)
