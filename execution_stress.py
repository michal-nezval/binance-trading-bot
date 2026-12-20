"""Change one execution assumption at a time for the same intraday signals."""
import csv
import math
from pathlib import Path

import early
import regime_minute as recent
from exits import DAY, Market, MARKETS, simulate, Exit
from market import stamp
from report import save_csv

OUT=Path("reports/execution")
SCENARIOS=(MARKETS[0],Market("less_volume",participation=.005),
           Market("more_slippage",slip=.002),MARKETS[1])


def original():
    orders=recent.orders
    leaders=recent.prepare_leaders(orders(recent.OUTPUT/"orders.csv"),False)
    rev=recent.prepare(orders(recent.EXITS/recent.LABEL/"orders.csv"))
    with (recent.OUTPUT/"signals.csv").open(encoding="utf-8") as file:
        selected={stamp(r["date"])//DAY for r in csv.DictReader(file) if r["leaders"]}
    return rev,leaders,selected


def frozen():
    groups,selected,_=early.generate()
    rev,leaders=early.prepare(groups)
    return rev,leaders,selected


def stress(name,folder,days,groups):
    rev,leaders,selected=groups
    switch=recent.combine(rev,leaders,selected)
    override={t:Exit("day",hold=1440) for t,_ in leaders}
    with (folder/"execution.csv").open(encoding="utf-8") as f:
        expected={r["market"]:r for r in csv.DictReader(f)
                  if r["model"]=="switch" and r["period"]=="full"}
    for market in SCENARIOS:
        row,logs,daily=simulate(switch,Exit("time"),market,overrides=override)
        cagr=(1+row[4])**(365.2425/days)-1
        if market.label in expected:
            src=expected[market.label]
            for k,x in (("net",row[4]),("minute_dd",row[6]),("cagr",cagr),("trades",row[2])):
                if not math.isclose(x,float(src[k]),abs_tol=1e-10):
                    raise ValueError(f"{name} {market.label} inconsistent {k}")
        top=sorted(daily,key=daily.get,reverse=True)[:3]
        print(name,market.label,row[2],f"{cagr:+.2%}",f"{row[6]:.2%}",f"{row[7]:+.2%}",flush=True)
        yield [name,market.label,market.participation,market.slip,row[2],row[4],
               cagr,row[6],row[7]," ".join(top),row[8],math.fsum(t[5] for t in logs)]


if __name__=="__main__":
    OUT.mkdir(exist_ok=True,parents=True)
    result=list(stress("2019-2020",early.OUT,(early.END-early.START)//DAY,frozen()))
    result.extend(stress("2022-2026_11",recent.OUTPUT,(recent.LAST-recent.FIRST)//DAY,original()))
    save_csv(OUT/"stress.csv","period case volume_share slip_per_side trades net cagr minute_dd ex3 top3 unfinished total_spent",
             result)
