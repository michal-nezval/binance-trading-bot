"""Separate the effect of avoiding an evening entry from the gain on the substitute purchase."""
import csv
import math
from dataclasses import replace

from btc_lead_delay import ROOT,load_impulses,combine
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate
from exits import MARKETS
from regime_test import FIRST,SPLIT
from report import save_csv
from rotation_data import panel
from rotation_run import load
from strength_plan import generate


def remove_impulse(plan):
    """Keep the original main order, including ones later than a selloff."""
    for batch in plan:
        retained=[g for g in batch if g[2] is None or g[2].name!="impulse"]
        if retained:
            yield retained


def run():
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    signals=load_impulses(bars,ROOT,True)
    with (ROOT/"combined.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["period"],r["rule"]):r for r in csv.DictReader(file)}
    rows=[]
    for market in MARKETS[:2]:
        for rule in ("weakest","oversold"):
            planned=combine(base,evening,signals[rule],market.delay)
            control=list(remove_impulse(planned))
            for label,start in (("full",FIRST),("recent",SPLIT)):
                stats,_=evaluate(control,trend,bars,market,start)
                before=ref[market.label,label,"original"]
                after=ref[market.label,label,rule]
                if stats[7]!=int(after["primary"]) or stats[9] or stats[10]:
                    raise ValueError("Incomplete primary selection")
                skip=stats[4]-float(before["cagr"])
                purchase=float(after["cagr"])-stats[4]
                if not math.isclose(skip+purchase,float(after["cagr"])-float(before["cagr"]),abs_tol=1e-10):
                    raise ValueError("Mismatched rates")
                rows.append([market.label,rule,label,*stats[:6],skip,purchase])
                print(market.label,rule,label,stats[0],*(f"{v:+.3%}" for v in (stats[4],skip,purchase)),flush=True)
    save_csv(ROOT/"control.csv","market rule period active wins losses net cagr dd skip_effect purchase_effect",rows)


if __name__=="__main__":
    run()
