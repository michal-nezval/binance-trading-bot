"""Replay portfolio loss controls, including start-date and transaction-cost sensitivity."""
import argparse
import csv
import math
from collections import Counter
from dataclasses import replace
from pathlib import Path

from exits import Exit, MARKETS, simulate
from engine import CAPITAL
from market import utc
from recovery import OUT as REFERENCE, Underwater, starts
from report import save_csv
from risk_policy import DAY, History, RULES
from rsi_size import groups
from rsi_split import compare, dataset
from technicals import guarded_budget

OUT=Path("reports/risk")


def replay(book,trend,rule,market,left,right,*,partial_log=None,stagger=False,capital=CAPITAL,
           reversal=None):
    history=History()
    trace=Underwater(capital)
    decisions=[]

    def orders():
        for t,batch in book:
            if not left<=t<right:
                continue
            sized=[]
            counts=Counter(o.time for o,_ in batch)
            for o,bars in batch:
                if o.time!=t and (not stagger or t//DAY!=o.time//DAY or t in trend or o.time in trend):
                    raise ValueError("Invalid staggered group")
                w=history.size(rule,o.time,o.pair,o.weight,counts[o.time],o.time in trend)
                sized.append((replace(o,weight=w),bars))
                decisions.append([utc(o.time),o.pair,int(o.time in trend),o.weight,w])
            if stagger and math.fsum(o.weight for o,_ in sized)>.60000001:
                raise ValueError("Excessive intraday allocation")
            yield t,sized

    def close(t,net,trades):
        if any(row[3]>0 for row in trades):
            history.close(t,net,[row[0] for row in trades if row[7]=="stop"])

    stats,log,days=simulate(orders(),reversal or Exit("time"),market,overrides=trend,
                            budget=guarded_budget,record=trace.record,on_close=close,partial_log=partial_log,
                            stagger=stagger,capital=capital)
    stats[5]=(1+stats[4])**(365.2425*DAY/(right-left))-1
    trace.finish(right,False)
    if not math.isclose(stats[6],trace.max_dd,abs_tol=1e-10):
        raise ValueError("Drawdown mismatch")
    if len(decisions)!=len(log):
        raise ValueError("Missing order in execution ledger")
    longest=max((e[6] for e in trace.episodes),default=0.)
    return [*stats[2:],longest,sum(d[-1]<d[-2] for d in decisions),
            sum(d[-1]>d[-2] for d in decisions)],days,decisions,log


FIELDS="trades days net cagr minute_dd ex3 unfinished longest_days reduced increased"


def run(name,rolling=False,stops=False):
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    rows,bars,periods,trend=dataset(name)
    book=list(groups("guarded",rows,bars))
    if stops:
        _,first,last=periods[-1]
        windows=[]
        for market in MARKETS[:2]:
            for left,right in starts(first,last):
                stats,*_=replay(book,trend,"stopped",market,left,right)
                windows.append(["stopped",market.label,utc(left)[:10],utc(right)[:10],*stats])
        save_csv(folder/"stopped_windows.csv","rule market start end_exclusive "+FIELDS,windows)
        return
    with (REFERENCE/name/"full.csv").open(encoding="utf-8") as file:
        check={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["exit"]=="unchanged"}
    summary,ledger,daily=[],[],{}
    for market in MARKETS:
        for rule in RULES:
            for period,left,right in periods:
                stats,days,decisions,log=replay(book,trend,rule,market,left,right)
                if rule=="unchanged":
                    ref=check[market.label,period]
                    for k,v in zip(FIELDS.split(),stats):
                        if k in ref and not math.isclose(float(ref[k]),v,abs_tol=1e-9):
                            raise ValueError("Reference mismatch: "+k)
                summary.append([rule,market.label,period,*stats])
                if period=="full":
                    daily["available" if rule=="unchanged" else rule,market.label]=days
                    ledger.extend([rule,market.label,*d,row[5],row[7],row[-1]]
                                  for d,row in zip(decisions,log,strict=True))
                    print(name,market.label,rule,*(f"{v:+.2%}" for v in stats[3:6]),
                          round(stats[7]),*stats[8:],flush=True)
    save_csv(folder/"summary.csv","rule market period "+FIELDS,summary)
    save_csv(folder/"decisions.csv","rule market utc pair trend weight new_weight basis reason net",ledger)
    save_csv(folder/"paired.csv","rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             compare(periods,daily,RULES[1:]))
    if rolling:
        _,first,last=periods[-1]
        windows=[]
        for market in MARKETS[:2]:
            for rule in ("unchanged","brake","adaptive"):
                for left,right in starts(first,last):
                    stats,*_=replay(book,trend,rule,market,left,right)
                    windows.append([rule,market.label,utc(left)[:10],utc(right)[:10],*stats])
        save_csv(folder/"windows.csv","rule market start end_exclusive "+FIELDS,windows)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("names",nargs="+",choices=("main","early","2021","top"))
    p.add_argument("--rolling",action="store_true")
    p.add_argument("--stops",action="store_true",help="Only run fresh 12-month starts for the per-pair stop rule")
    args=p.parse_args()
    for name in args.names:
        run(name,args.rolling,args.stops)
