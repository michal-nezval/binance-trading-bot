"""Reconcile the direct return with changes in risk sizing on later purchases."""
import csv
import math
from collections import defaultdict
from dataclasses import replace

from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate
from exits import MARKETS
from premium_combined import paired
from regime_test import FIRST,SPLIT
from report import save_csv
from rotation_data import panel
from rotation_run import load
from selloff_replay import OUT,plans,combine
from spot_archive import DAY
from strength_plan import generate


def purchase_returns(legs):
    results=defaultdict(list)
    for day,kind,net,filled in legs:
        results[kind].append(net)
    return {k:math.prod(1+x for x in v)-1 for k,v in results.items()}


def run():
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    cases=plans(data,bars)
    excluded={o.time//DAY for o in cases["direct"]}
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard") if o.time//DAY not in excluded]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    with (OUT/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"],r["rule"]):r for r in csv.DictReader(file)}
    rows=[]
    for mode in MARKETS[:2]:
        for label,left in (("full",FIRST),("recent",SPLIT)):
            for rule in ("skip","direct","buyers"):
                plan=combine(base,evening,cases[rule],mode.delay)
                for independent in (False,True):
                    if rule=="skip" and independent:
                        continue
                    parts=[]
                    result,_=evaluate(plan,trend,bars,mode,left,parts=parts,independent_impulse=independent)
                    if result[9] or result[10]:
                        raise ValueError("Incomplete order")
                    if not independent:
                        if not math.isclose(result[3],float(refs[mode.label,label,rule]["net"]),abs_tol=1e-10):
                            raise ValueError("Shared cooldown changed")
                        shared=parts
                    if rule=="skip":
                        baseline=parts
                    gains=purchase_returns(parts)
                    if not math.isclose(math.prod(1+r for r in gains.values()),1+result[3],abs_tol=1e-10):
                        raise ValueError("Trade types do not match cash return")
                    delta,ex3=paired(baseline,parts)
                    change,_=paired(shared,parts)
                    rows.append([mode.label,label,rule,int(independent),*result[:6],gains.get("impulse",0.),
                                 gains["base"],gains["extra"],delta,ex3,change])
                    print(mode.label,label,rule,independent,*(f"{v:+.3%}" for v in
                          (result[4],gains.get("impulse",0.),delta,ex3,change)),flush=True)
    save_csv(OUT/"cooldown.csv","market period rule isolated active wins losses net cagr dd impulse_net "
             "primary_net evening_net vs_skip vs_skip_ex3 vs_shared",rows)


if __name__=="__main__":
    run()
