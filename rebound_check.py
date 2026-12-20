"""Replay the same frozen sell-pressure rule on the other four markets and on all eight."""
import argparse
import csv
import math

from daily_frequency import PAIRS,merge,extra_orders
from exits import MARKETS
from market import STEP,utc
from rebound_flow import observe,OUT
from regime_test import FIRST,LAST,ORIGIN,SPLIT
from report import save_csv
from risk_replay import FIELDS
from rotation_data import panel,POOL
from rotation_run import load
from spot_archive import ASSETS
from strength_plan import generate
from strength_replay import simulate
from strength_size import raise_confirmed

OTHER=tuple(a for a in ASSETS if a not in PAIRS)
PERIODS=(("full",FIRST,LAST),("recent",SPLIT,LAST),("skip_nov24",FIRST,LAST))


def additional(a,assets):
    for o in extra_orders(a,"dip2",assets):
        i=(o.time-ORIGIN)//STEP
        if observe(a[:,POOL.index(o.pair[:-4])],i).accept("absorb"):
            yield o


def models(a):
    base,trend=generate(a)["main","both"]
    boosted=raise_confirmed(base,trend)
    plans={("base","original"):(base,trend),("base","boost"):(boosted,trend)}
    for label,pool in (("initial",PAIRS),("other",OTHER),("eight",ASSETS)):
        orders=list(additional(a,pool))
        plans[label,"alone"]=({o.time:[o] for o in orders},{})
        plans[label,"combined"]=(merge(base,orders)[0],trend)
        plans[label,"boost"]=(merge(boosted,orders)[0],trend)
        print(label,len(orders),"signals",flush=True)
    return plans


def run(online):
    a=panel()
    plans=models(a)
    bars=load(plans,a,online)
    with (OUT/"summary.csv").open(encoding="utf-8") as file:
        ref={(r["model"],r["market"],r["period"]):r for r in csv.DictReader(file)
             if r["drop"]=="2" and r["rule"]=="absorb"}
    summary,ledger=[],[]
    for (pool,model),(orders,trend) in plans.items():
        for market in MARKETS[:2]:
            for period in PERIODS:
                stats,days,decisions,trades=simulate(orders,trend,bars,market,period)
                if pool=="initial" and model!="boost" and period[0]!="skip_nov24":
                    row=ref[model,market.label,period[0]]
                    if any(not math.isclose(x,float(row[k]),abs_tol=1e-10)
                           for k,x in zip(FIELDS.split(),stats,strict=True)):
                        raise ValueError("Reference strategy changed")
                summary.append([pool,model,market.label,period[0],*stats])
                if period[0]=="full":
                    print(pool,model,market.label,stats[1],*(f"{v:+.2%}" for v in stats[3:6]),flush=True)
                    ledger.extend([pool,model,market.label,d,r] for d,r in days.items())
    save_csv(OUT/"checks.csv","pool model market period "+FIELDS,summary)
    save_csv(OUT/"daily.csv","pool model market day net",ledger)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
