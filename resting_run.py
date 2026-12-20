"""Compare passive evening limits against account 14 without changing running accounts."""
import csv
import math
from dataclasses import replace

from daily_fit import OUT as ROOT
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate,schedule
from exits import MARKETS
from market import STEP
from regime_test import FIRST,SPLIT,ORIGIN
from report import save_csv
from resting import Limits,executor
from rotation_data import panel,POOL
from rotation_run import load
from strength_plan import generate

OUT=ROOT/"limits"
CASES={"market":None,**{f"dip_{bps}":Limits(bps/10000) for bps in (10,25,50,100,200)},
       "close_25":Limits(.0025,confirmation=True),"close_100":Limits(.01,confirmation=True),
       "wide_25":Limits(.0025,profit=.012),"wide_100":Limits(.01,profit=.012)}


def inputs():
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    refs={}
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
        refs[o.time]=data[3,POOL.index(o.pair[:-4]),(o.time-ORIGIN)//STEP-1]
    return list(schedule(base,evening,True)),trend,bars,refs


def summarize(result,parts,log):
    gains=[x for _,kind,x,count in parts if kind=="extra" and count]
    candidates=sum(kind=="extra" for _,kind,_,_ in parts)
    if not math.isclose(math.prod(1+x for x in gains)-1,result[6],abs_tol=1e-10):
        raise ValueError("Invalid evening attribution")
    if log and (len(log)!=candidates or sum(r[4]>0 for r in log)!=len(gains)):
        raise ValueError("Missing or repeated passive fills")
    return [candidates,candidates-len(gains),len(gains),sum(x>0 for x in gains),
            math.prod(1+x for x in sorted(gains)[:-3])-1,
            sum(r[7]=="limit" for r in log),sum(r[7]=="stop" for r in log),
            sum(r[7]=="gap" for r in log),sum(r[9]>0 and r[7]!="limit" for r in log),
            math.fsum(r[-1] for r in log) if log else None]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    plan,trend,bars,refs=inputs()
    with (ROOT/"switch.csv").open(encoding="utf-8") as file:
        checks={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["switch"]=="1"}
    rows,trades,returns=[],[],[]
    for key,limits in CASES.items():
        for market in MARKETS[:2]:
            for label,start in (("full",FIRST),("recent",SPLIT)):
                log,parts=[],[]
                fill=executor(refs,limits,log) if limits else None
                result,_=evaluate(plan,trend,bars,market,start,parts=parts,extra_executor=fill)
                if not limits:
                    check=checks[market.label,label]
                    for j,k in enumerate(("active","wins","losses","net","cagr","dd","extra_net")):
                        if not math.isclose(result[j],float(check[k]),abs_tol=1e-10):
                            raise ValueError("Account 14 reference mismatch")
                extra=summarize(result,parts,log)
                rows.append([key,market.label,label,*result,*extra])
                if label=="full":
                    trades.extend([key,market.label,*r] for r in log)
                    returns.extend([key,market.label,*r] for r in parts)
                    print(key,market.label,result[0],*extra[2:4],*(f"{v:+.3%}" for v in
                          (result[4],result[5],result[6],extra[4])),*result[9:11],flush=True)
    save_csv(OUT/"summary.csv","rule market period active wins losses net cagr dd extra_net "
             "original_signals forced_exits missed unfinished ex3 candidates unfilled entries extra_wins "
             "extra_ex3 limit_sales stop_sales gaps partial_sales extra_pnl",rows)
    save_csv(OUT/"trades.csv","rule market planned_utc pair entry_utc last_sale_utc qty paid proceeds "
             "reason residual limit_qty pnl",trades)
    save_csv(OUT/"parts.csv","rule market day kind net filled",returns)


if __name__=="__main__":
    run()
