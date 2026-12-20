"""Freeze one reversal clock per UTC month using only prior paired paper returns."""
import argparse
import csv
import math
from collections import Counter

from exits import Exit, MARKETS, simulate
from market import utc
from report import save_csv
from reversal_timing import OUT, RULES, prepare, schedule
from spot_archive import DAY, months
from technicals import guarded_budget

LOOKBACK=12


def choose(history,month):
    """Score only the last twelve distinct signal days preceding this month.

    Drop each alternative's best relative day. It must beat the baseline
    in both execution models after that omission. Ties keep the baseline.
    """
    prior=sorted(d for d in history if d[:7]<month)[-LOOKBACK:]
    scores={"original":0.}
    if len(prior)==LOOKBACK:
        for rule in RULES[1:]:
            margins=[]
            for market in MARKETS[:2]:
                m=market.label
                changes=[history[d][rule,m]-history[d]["original",m] for d in prior]
                margins.append((math.fsum(changes)-max(changes))/(LOOKBACK-1))
            scores[rule]=min(margins)
    return max(scores,key=scores.get),prior,scores


def learn(usual,cache,trend,periods):
    _,left,right=periods[-1]
    reversals=[b for b in usual if b[0] not in trend]
    candidates={r:{utc(t)[:10]:(t,g) for t,g in schedule(r,reversals,cache,trend)} for r in RULES}
    history={}
    decisions=[]
    result=[]
    choices={}
    for month in months(utc(left)[:7],utc(right)[:7]):
        selected,prior,scores=choose(history,month)
        decisions.append([month,selected,len(prior),prior[-1] if prior else "",
                          *(scores.get(r,"") for r in RULES)])
        for t,g in usual:
            d=utc(t)[:10]
            if d[:7]!=month:
                continue
            if t in trend:
                result.append((t,g))
                continue
            if d in history:
                raise ValueError("Multiple signals on the same day")
            choices[d]=selected
            if d in candidates[selected]:
                result.append(candidates[selected][d])
            # Counterfactuals use identical starting cash and a zero return for a
            # skipped day. None can affect the decision already fixed for this month.
            history[d]={}
            for rule,days in candidates.items():
                for market in MARKETS[:2]:
                    pnl=0.
                    if d in days:
                        row,_,_=simulate([days[d]],Exit("time"),market,
                                         budget=guarded_budget,stagger=True)
                        pnl=row[4]
                    history[d][rule,market.label]=pnl
    return result,decisions,history,choices


def run(name):
    folder=OUT/name
    usual,cache,periods,trend=prepare(name)
    book,decisions,history,choices=learn(usual,cache,trend,periods)
    save_csv(folder/"selection.csv","month rule prior_days last_observation "+" ".join(RULES),decisions)
    save_csv(folder/"training.csv","date chosen rule market return",
             ([d,choices[d],r,m,v] for d,values in history.items() for (r,m),v in values.items()))
    with (folder/"summary.csv").open(encoding="utf-8") as file:
        original={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    print(name,Counter(choices.values()),flush=True)
    summary=[]
    for market in MARKETS:
        for period,left,right in periods:
            subset=[g for g in book if left<=g[0]<right]
            row,log,days=simulate(subset,Exit("time"),market,overrides=trend,
                                  budget=guarded_budget,stagger=True)
            row[5]=(1+row[4])**(365.2425*DAY/(right-left))-1
            ref=original[market.label,period]
            delta=row[5]-float(ref["cagr"])
            summary.append([market.label,period,*row[2:],delta])
            if period=="full":
                print(name,market.label,*(f"{v:+.2%}" for v in row[5:8]),f"delta {delta:+.2%}",flush=True)
                if market.label=="normal":
                    save_csv(folder/"adaptive.csv",
                             "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",log)
    save_csv(folder/"adaptive_summary.csv","market period trades days net cagr minute_dd ex3 unfinished cagr_delta",summary)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("names",nargs="+",choices=("main","top","early","2021"))
    for name in parser.parse_args().names:
        run(name)
