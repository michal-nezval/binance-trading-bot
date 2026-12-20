"""Isolate exposure from a second-minute retry on the primary leg of account 14."""
import csv
import math
from dataclasses import replace

from daily_fit import OUT as DAILY
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate,schedule
from exits import MARKETS,simulate
from minute_spot import MINUTE
from premium_combined import paired
from regime_test import FIRST,SPLIT
from report import save_csv
from rotation_data import panel
from rotation_run import load
from strength_plan import generate
from strength_size import raise_confirmed

OUT=DAILY/"retry"


def primary(retry,events):
    def execute(groups,policy,market,**options):
        pieces=[]
        result=simulate(groups,replace(policy,retry=retry),replace(market,delay=0),
                        partial_log=pieces,**options)
        if any(at-t!=MINUTE or qty<=0 or cost>=0 for _,t,at,qty,cost in pieces):
            raise ValueError("Invalid extra purchase")
        events.extend(pieces)
        return result
    return execute


def run():
    a=panel()
    base,trend=generate(a)["main","both"]
    bars=load({"base":(base,trend)},a,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(a,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,a)
    with (DAILY/"switch.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["switch"]=="1"}
    plans={size:list(schedule(orders,evening,True)) for size,orders in
           (("current",base),("larger",raise_confirmed(base,trend)))}
    rows,trades,events=[],[],[]
    for mode in MARKETS[:2]:
        for label,start in (("full",FIRST),("recent",SPLIT)):
            before={}
            for size,plan in plans.items():
                for case in ("original","first","retry"):
                    parts,pieces=[],[]
                    execute=None if case=="original" else primary(case=="retry",pieces)
                    result,ledger=evaluate(plan,trend,bars,mode,start,parts=parts,base_executor=execute)
                    if case=="original" and size=="current":
                        for i,key in enumerate(("active","wins","losses","net","cagr","dd","extra_net")):
                            if not math.isclose(result[i],float(ref[mode.label,label][key]),abs_tol=1e-10):
                                raise ValueError("Original account mismatch")
                        baseline=parts
                    if case=="first":
                        before[size]=parts
                    delta,ex3=paired(baseline,parts)
                    change,robust=paired(before[size],parts) if case=="retry" else (None,None)
                    prefix=[mode.label,label,size,case]
                    rows.append([*prefix,*result,len(pieces),-math.fsum(r[-1] for r in pieces),delta,ex3,change,robust])
                    print(*prefix,result[1],f"{result[4]:+.3%}",f"{result[5]:.3%}",len(pieces),
                          f"{delta:+.3%}",f"{ex3:+.3%}",result[9:11],flush=True)
                    if label=="full":
                        trades.extend([mode.label,size,case,*r] for r in ledger)
                        events.extend([mode.label,size,*r] for r in pieces)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"summary.csv","market period size entry active wins losses net cagr dd extra_net "
             "original_signals forced_exits missed unfinished ex3 retries spent relative relative_ex3 "
             "vs_first vs_first_ex3",rows)
    save_csv(OUT/"trades.csv","market size entry day extra pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"purchases.csv","market size pair planned_ms retry_ms quantity cash_change",events)


if __name__=="__main__":
    run()
