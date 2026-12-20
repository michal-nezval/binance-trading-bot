"""Reset account 16 at each UTC month boundary, including the seven-day stop history."""
import csv
import statistics
from dataclasses import replace

from book_stress import engine,profile
from daily_consistency import OUT,ROOT
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import schedule,evaluate
from exits import MARKETS
from market import utc
from prior_size import sizing
from recovery import starts
from regime_test import FIRST,LAST
from report import save_csv
from rotation_data import panel
from rotation_run import load
from strength_plan import generate


def summary(rows):
    if not rows or len(set(r[2] for r in rows))!=len(rows):
        raise ValueError("Missing or repeated start")
    for r in rows:
        if not (0<=r[8]<=1 and r[4]>=r[5]+r[6] and r[9]<=r[7]+1e-10):
            raise ValueError("Invalid yearly account metrics")
    gains=[r[7] for r in rows]
    return [len(rows),sum(g>0 for g in gains),min(gains),statistics.median(gains),max(gains),
            max(r[8] for r in rows),sum(g>=.30 and r[8]<=.20 for g,r in zip(gains,rows,strict=True)),
            sum(r[9]>0 for r in rows),sum(r[10]>0 for r in rows)]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    plan=list(schedule(base,evening,True))
    with (ROOT.parent/"strength/windows.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["start"]):r for r in csv.DictReader(file) if r["rule"]=="both"}
    params=profile()
    rows,results=[],[]
    for mode in MARKETS[:2]:
        for rule in ("original","both","stress"):
            one=[]
            for left,right in starts(FIRST,LAST):
                begin,end=utc(left)[:10],utc(right)[:10]
                executor=engine(rule,params,{},trend,[])
                r,log=evaluate(plan,trend,bars,mode,left,right=right,
                               size_rule=sizing("half_evening",set()),
                               base_executor=executor,extra_executor=executor)
                base_ref=ref[mode.label,begin]
                if r[9] or r[10] or base_ref["end_exclusive"]!=end or not all(begin<=x[0]<end for x in log):
                    raise ValueError("Unsettled order or misaligned account")
                one.append([mode.label,rule,begin,end,*r[:4],r[5],r[11],r[6],float(base_ref["net"])])
            rows.extend(one)
            stats=summary(one)
            results.append([mode.label,rule,*stats])
            print(mode.label,rule,*stats,flush=True)
    save_csv(OUT/"windows.csv","market rule start stop_exclusive active wins losses net dd ex3 evening_net account11",rows)
    save_csv(OUT/"rolling.csv","market rule windows positive worst median best deepest target positive_ex3 evening_positive",results)


if __name__=="__main__":
    run()
