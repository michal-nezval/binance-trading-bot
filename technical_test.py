"""Matched tests of single technical filters on the same entry opportunities."""
import argparse
import csv
import math
from itertools import groupby

import numpy as np

from breadth import history, PERIODS
from exits import BASKETS, Exit, MARKETS, simulate, SERIES, bars_for
from market import STEP, utc
from minute_spot import DEV, CHECK
from regime_minute import orders, archive, combine
from regime_test import replay, ORIGIN
from report import save_csv
from spot_archive import DAY
from technicals import snapshot, WINDOW, RULES
from universe import OUT, NAMES, RANKS


def signal(panel,o,names=NAMES,origin=ORIGIN):
    # Planned entry follows a waiting candle. At the decision that candle
    # has just opened, so the final input is the candle immediately before it.
    stop=(o.time-origin)//STEP-1
    if stop<WINDOW:
        raise ValueError("History too short")
    x=panel[3,names.index(o.pair[:-4]),stop-WINDOW:stop]
    return snapshot(x) if np.isfinite(x).all() else None


def load(folder,panel):
    path=folder/"original.csv"
    with path.open(encoding="utf-8") as file:
        kinds=[bool(int(r["trend"])) for r in csv.DictReader(file)]
    return [(o,trend,signal(panel,o)) for o,trend in zip(orders(path),kinds,strict=True)]


def passed(ev,rule,trend):
    if rule=="available":
        return ev is not None
    return rule=="original" or (ev is not None and ev.accept(rule,trend))


def screen(data):
    summary=[]
    for name in ("main",*RANKS):
        rows=load(OUT/name,data)
        save_csv(OUT/name/"indicators.csv","pair signal_close_utc trend close ema20 ema50 rsi14 macd signal lower upper",
                 ([o.pair,utc(o.time-STEP),int(t),*(vars(ev).values() if ev else [""]*8)] for o,t,ev in rows))
        for rule in RULES:
            rev,mom={},{}
            for o,trend,ev in rows:
                if passed(ev,rule,trend):
                    (mom if trend else rev).setdefault(o.time//DAY*DAY,[]).append(o)
            for period,left,right in PERIODS:
                stats,_,_=replay(data,NAMES,rev,mom,left,right)
                summary.append([name,rule,period,*stats])
            print(name,rule,stats[0],*(f"{r[6]:+.2%}" for r in summary[-3:]),f"DD {stats[4]:.2%}")
    save_csv(OUT/"technical.csv","portfolio rule period trades days net cagr dd15m ex3",summary)


def minute_bars(o):
    if o.pair[:-4] in DEV+CHECK and not (SERIES/f"{o.pair}-{o.time}.json").exists():
        return archive(o)
    return bars_for(o)


def inputs(name,panel):
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    if name=="early":
        import early
        groups,selected,a=early.generate()
        rev,leaders=early.prepare(groups)
        trend_times={t for t,g in leaders}
        batches=combine(rev,leaders,selected)
        rows=[(o,t in trend_times,signal(a,o,early.EARLY,early.ORIGIN)) for t,g in batches for o,b in g]
        bars={(o.pair,o.time):b for t,g in batches for o,b in g}
        periods=early.PERIODS
        reference=early.OUT/"execution.csv"
    else:
        rows=load(folder,panel)
        bars={(o.pair,o.time):minute_bars(o) for o,_,_ in rows}
        periods=PERIODS
        reference=OUT.parent/"regime"/"main"/"execution.csv"
    return rows,bars,periods,reference


def verify(name,panel):
    folder=OUT/name
    rows,bars,periods,reference=inputs(name,panel)
    print(name,sum(ev is None for o,t,ev in rows),"missing indicator windows",flush=True)
    overrides={o.time:Exit("day",hold=1440) for o,t,_ in rows if t}
    summary=[]
    daily=[]
    for rule in RULES+(("available",) if any(ev is None for o,t,ev in rows) else ()):
        accepted=[o for o,t,ev in rows if passed(ev,rule,t)]
        groups=[(t,[(o,bars[o.pair,o.time]) for o in group])
                for t,group in groupby(accepted,key=lambda o:o.time)]
        for market in MARKETS:
            for period,left,right in periods:
                subset=[g for g in groups if left<=g[0]<right]
                row,log,days=simulate(subset,Exit("time"),market,overrides=overrides)
                row[5]=(1+row[4])**(365.2425*DAY/(right-left))-1
                summary.append([rule,market.label,period,*row[2:]])
                if period=="full":
                    if name in ("main","early") and rule=="original":
                        with reference.open(encoding="utf-8") as f:
                            ref=next(r for r in csv.DictReader(f) if r["model"]=="switch"
                                     and r["period"]==period and r["market"]==market.label)
                        if not math.isclose(row[4],float(ref["net"]),abs_tol=1e-10):
                            raise ValueError("Different baseline")
                    print(name,rule,market.label,row[2],*(f"{x:+.2%}" for x in row[5:8]),flush=True)
                    daily.extend([rule,market.label,d,x] for d,x in days.items())
                    if market.label=="normal":
                        save_csv(folder/f"{rule}_ledger.csv",
                                 "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",log)
    save_csv(folder/"minute.csv","rule market period trades days net cagr minute_dd ex3 unfinished",summary)
    save_csv(folder/"returns.csv","rule market date return",daily)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--minutes",choices=("main","top","early"))
    args=parser.parse_args()
    panel=None if args.minutes=="early" else np.concatenate([history(n) for n in BASKETS],axis=1)
    if args.minutes:
        verify(args.minutes,panel)
    else:
        screen(panel)
