"""Incremental effect of a broad-market trigger on the existing daily account."""
import csv
import math
from dataclasses import replace

from cross_breadth import plans,OUT
from daily_fit import OUT as DAILY
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import schedule,evaluate
from exits import Exit,MARKETS
from regime_test import FIRST,SPLIT
from report import save_csv
from rotation_data import panel
from rotation_run import load
from strength_plan import generate


def combine(base,evening,orders):
    morning=[o for batch in orders.values() for o in batch]
    rules={o.time:Exit("breadth",hold=1440,lead=30) for o in morning}
    return list(schedule(base,evening+morning,True,policies=rules))


def components(parts):
    result=[]
    for kind in ("base","breadth","extra"):
        trades=[gain for _,k,gain,count in parts if k==kind and count]
        result.extend([len(trades),sum(g>0 for g in trades),math.prod(1+g for g in trades)-1,
                       math.prod(1+g for g in sorted(trades)[:-3])-1])
    return result


def run():
    data=panel()
    base,trend=generate(data)["main","both"]
    books=plans(data)
    bars=load({"base":(base,trend),**books},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    with (DAILY/"switch.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["switch"]=="1"}
    rows,log=[],[]
    for width,(orders,_) in {0:({},{}),**books}.items():
        plan=combine(base,evening,orders)
        for market in MARKETS[:2]:
            for label,start in (("full",FIRST),("recent",SPLIT)):
                parts=[]
                result,ledger=evaluate(plan,trend,bars,market,start,parts=parts)
                split=components(parts)
                if not math.isclose(math.prod(1+v for v in split[2::4]),1+result[3],abs_tol=1e-10):
                    raise ValueError("Component returns do not match combined account")
                if width==0:
                    ref=refs[market.label,label]
                    for j,k in enumerate(("active","wins","losses","net","cagr","dd","extra_net")):
                        if not math.isclose(result[j],float(ref[k]),abs_tol=1e-10):
                            raise ValueError("Reference mismatch: "+k)
                rows.append([width,market.label,label,*result,*split])
                if label=="full":
                    log.extend([width,market.label,*r] for r in parts)
                print(width,market.label,label,*result[:2],*(f"{v:+.2%}" for v in
                      (result[4],result[5],result[6],split[6],split[7])),*result[9:11],flush=True)
    details=" ".join(f"{k}_{v}" for k in ("base","breadth","evening") for v in ("count","wins","net","ex3"))
    save_csv(OUT/"combined.csv","width market period active wins losses net cagr dd extra_net "
             "original_signals forced_exits missed unfinished ex3 "+details,rows)
    save_csv(OUT/"parts.csv","width market day kind net filled",log)


if __name__=="__main__":
    run()
