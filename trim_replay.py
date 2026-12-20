"""One intraday adjustment for leaders. Recompute inventory and future sizing."""
import argparse
import csv
import math
from dataclasses import replace
from pathlib import Path

from exits import MARKETS
from market import utc
from report import save_csv
from risk_replay import FIELDS, OUT as PRIOR, replay
from rsi_size import groups
from rsi_split import compare, dataset

OUT=Path("reports/trim")
RULES=("original","fixed","profit","weak","selling","fade")
ADDITIONS=("original","immediate","fixed","weak","selling","dip")
SCALED=("original","immediate","profit","fade")


def run(name,add=False,scaled=False):
    rows,bars,periods,trend=dataset(name)
    book=list(groups("guarded",rows,bars))
    folder=(OUT/"scaled" if scaled else OUT/"add" if add else OUT)/name
    rules=SCALED if scaled else ADDITIONS if add else RULES
    folder.mkdir(exist_ok=True,parents=True)
    with (PRIOR/name/"summary.csv").open(encoding="utf-8") as file:
        ref={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="stopped"}
    summary,parts,daily=[],[],{}
    for market in MARKETS:
        for rule in rules:
            policy=trend if rule=="original" else {
                t:(replace(p,add=rule) if add or rule=="immediate" else replace(p,trim=rule))
                for t,p in trend.items()}
            sized=book
            if scaled and rule not in ("original","immediate"):
                sized=[(t,[(replace(o,weight=min(.60/len(batch),.35,1.5*o.weight)),b)
                           for o,b in batch] if t in trend else batch) for t,batch in book]
            for period,left,right in periods:
                pieces=[]
                row,days,_,trades=replay(sized,policy,"stopped",market,left,right,partial_log=pieces)
                base=ref[period,market.label]
                if rule=="original" and any(not math.isclose(float(base[k]),v,abs_tol=1e-10)
                                            for k,v in zip(FIELDS.split(),row)):
                    raise ValueError("Reference changed")
                n=len(set((a,t) for a,t,*_ in pieces))
                summary.append([rule,market.label,period,*row,n,row[3]-float(base["cagr"])])
                if period=="full":
                    daily["available" if rule=="original" else rule,market.label]=days
                    parts.extend([rule,market.label,a,utc(t),utc(i),q,v] for a,t,i,q,v in pieces)
                    print(name,market.label,rule,n,*(f"{x:+.2%}" for x in row[3:6]),flush=True)
                    if market.label=="normal":
                        save_csv(folder/(rule+".csv"),
                                 "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",
                                 trades)
    save_csv(folder/"partial.csv","rule market pair planned_utc executed_utc quantity cash_flow",parts)
    save_csv(folder/"summary.csv","rule market period "+FIELDS+" adjusted added_cagr",summary)
    save_csv(folder/"paired.csv","rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             compare(periods,daily,rules[1:]))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("names",nargs="+",choices=("main","early","2021","top"))
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--add",action="store_true")
    mode.add_argument("--scaled",action="store_true")
    args=parser.parse_args()
    for name in args.names:
        run(name,args.add,args.scaled)
