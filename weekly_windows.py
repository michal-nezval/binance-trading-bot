"""Rebuild the weekly account with fresh cash, no positions and no previous purchases."""
import csv
import math
import statistics
from datetime import datetime
from dataclasses import replace

from book_stress import profile,engine
from daily_consistency import OUT as DAILY
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate,schedule
from exits import MARKETS
from market import utc
from prior_size import sizing
from recovery import starts
from regime_test import FIRST,LAST
from report import save_csv
from rotation_data import panel
from rotation_run import load
from strength_plan import generate
from weekly_policy import allowed
from weekly_replay import OUT,activity

RULES=("rolling","clock","reserve")
FIELDS="market book rule start stop_exclusive active net dd ex3 extra_net weeks active_weeks win_weeks loss_weeks max_idle empty_windows windows max_hours gaps_168 daily selective"


def gaps(log):
    """Measure gaps in elapsed time, excluding skips and simultaneous multi-asset buys."""
    times=sorted({datetime.fromisoformat(r[3]) for r in log if r[5]>0})
    for a,b in zip(times,times[1:]):
        yield a.isoformat(" "),b.isoformat(" "),(b-a).total_seconds()/3600


def summary(rows):
    if not rows or len({r["start"] for r in rows})!=len(rows):
        raise ValueError("Duplicate or missing initial date")
    values=[r["net"] for r in rows]
    return [len(rows),sum(g>0 for g in values),min(values),statistics.median(values),max(values),
            max(r["dd"] for r in rows),sum(r["net"]>=.3 and r["dd"]<=.2 for r in rows),
            sum(r["ex3"]>0 for r in rows),sum(r["extra_net"]>0 for r in rows),
            sum(r["net"]>r["daily"] for r in rows),sum(r["active_weeks"]==r["weeks"] for r in rows),
            sum(not r["gaps_168"] for r in rows),max(r["max_hours"] for r in rows),
            sum(r["win_weeks"]>r["loss_weeks"] for r in rows)]


def inputs():
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    return list(schedule(base,evening,True)),trend,bars


def replay(plan,trend,bars,mode,executor,rule,left,right):
    stats,log=evaluate(plan,trend,bars,mode,left,right=right,
                       size_rule=sizing("half_evening",set()),allow_extra=allowed(rule),
                       base_executor=executor,extra_executor=executor)
    coverage,_=activity(log,left,right)
    spacing=list(gaps(log))
    if stats[9] or stats[10] or not spacing:
        raise ValueError("Incomplete simulation")
    return [stats[0],stats[3],stats[5],stats[11],stats[6],*coverage,
            max(r[2] for r in spacing),sum(r[2]>168 for r in spacing)],spacing


def run():
    plan,trend,bars=inputs()
    params=profile()
    with (DAILY/"windows.csv").open(encoding="utf-8") as file:
        daily={(r["market"],r["rule"],r["start"]):r for r in csv.DictReader(file)}
    with (OUT/"summary.csv").open(encoding="utf-8") as file:
        ref={r["market"]:r for r in csv.DictReader(file) if r["period"]=="full" and r["rule"]=="rolling"}
    rows,results,events,full=[],[],[],[]
    periods=starts(FIRST,LAST)
    for book in ("original","stress"):
        for mode in MARKETS[:2]:
            for name in RULES:
                one=[]
                key=[mode.label,book,name]
                for left,right in [(FIRST,LAST),*periods]:
                    begin,end=utc(left)[:10],utc(right)[:10]
                    executor=engine(book,params,{},trend,[])
                    values,spacing=replay(plan,trend,bars,mode,executor,name,left,right)
                    if (left,right)==(FIRST,LAST):
                        if book=="original" and name=="rolling":
                            for i,k in ((0,"active"),(1,"net"),(2,"dd"),(6,"active_weeks"),(7,"win_weeks")):
                                if not math.isclose(values[i],float(ref[mode.label][k]),abs_tol=1e-9):
                                    raise ValueError("Reference mismatch "+k)
                        events.extend([*key,*r] for r in spacing)
                        full.append([*key,begin,end,*values])
                        continue
                    base=daily[mode.label,book,begin]
                    if end!=base["stop_exclusive"]:
                        raise ValueError("Window mismatch")
                    row=[*key,begin,end,*values,float(base["net"]),float(base["account11"]) if book=="original" else None]
                    one.append(dict(zip(FIELDS.split(),row,strict=True)))
                    rows.append(row)
                stats=summary(one)
                print(*key,*[round(x,4) for x in stats],flush=True)
                results.append([*key,*stats])
            save_csv(OUT/"spacing.csv","market book rule previous_utc next_utc hours",events)
            save_csv(OUT/"continuous.csv",FIELDS.rsplit(" ",2)[0],full)
            save_csv(OUT/"windows.csv",FIELDS,rows)
            save_csv(OUT/"annual.csv","market book rule starts positive worst median best deepest target "
                     "positive_ex3 positive_extra beats_daily all_weeks within_168 max_hours more_wins",results)


if __name__=="__main__":
    run()
