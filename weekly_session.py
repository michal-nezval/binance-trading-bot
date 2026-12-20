"""Vary start time and holding horizon independently, keeping the weekly purchase rule."""
import csv
import math
from collections import defaultdict
from dataclasses import replace
from datetime import date,timedelta

from book_stress import profile,engine
from daily_frequency import extra_orders,window
from daily_policy import SLOTS,EVENING_WEIGHT
from daily_shock import quarantined
from daily_switch import evaluate,schedule
from exits import MARKETS
from market import utc
from prior_size import sizing
from regime_test import FIRST,SPLIT,LAST
from report import save_csv
from rotation_data import panel
from rotation_run import load
from spot_archive import DAY
from strength_plan import generate
from weekly_policy import allowed
from weekly_replay import OUT as ROOT,activity
from weekly_windows import gaps

OUT=ROOT/"session"


def attribution(log,left,right):
    """Keep only whole UTC weeks. A skipped order does not make a week active."""
    _,weeks=activity(log,left,right)
    buckets=defaultdict(list)
    for r in log:
        day=date.fromisoformat(r[0])
        buckets[day-timedelta(days=day.weekday())].append(r)
    for start,_,n,_,net in weeks:
        rows=buckets[start]
        main,extra=[[r for r in rows if r[1]==i and r[5]>0] for i in (0,1)]
        a,b=[math.fsum(r[-1] for r in group) for group in (main,extra)]
        if bool(n)!=bool(main or extra) or (net>0)!=(a+b>0) and abs(net)>1e-12:
            raise ValueError("Weekly accounting mismatch")
        kind=("mixed" if extra else "main") if main else ("extra" if extra else "idle")
        yield [start.isoformat(),kind,len(main),len(extra),a,b,a+b,net]


def horizon(plan,long):
    return [[(t,b,replace(p,hold=1440) if long and p else p) for t,b,p in group] for group in plan]


def build(data,base,original,slot,blocked):
    bars=dict(original)
    orders=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard",slot=slot)
            if o.time//DAY*DAY not in blocked]
    plan=list(schedule(base,orders,True))
    for group in plan:
        for t,b,p in group:
            if p:
                o,=b
                bars[o.pair,t]=window(o,data)
    if {t for group in plan for t,b,p in group if not p}!=set(base):
        raise ValueError("Missing primary entry")
    return plan,bars


def observed():
    rows=defaultdict(list)
    with (ROOT/"execution/quote_trades.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["delay_s"]=="13" and r["book"]=="median":
                rows[r["period"]].append([r["planned_utc"][:10],int(r["extra"]),r["pair"],r["planned_utc"],
                                          r["last_sale_utc"],float(r["paid"]),r["reason"],0.,float(r["pnl"])])
    for period,left in (("full",FIRST),("recent",SPLIT)):
        if not rows[period]:
            raise ValueError("No entry observations")
        for r in attribution(rows[period],left,LAST):
            yield [period,*r]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"source.csv","period monday kind main extra main_pnl extra_pnl pnl net",list(observed()))
    data=panel()
    base,trend=generate(data)["main","both"]
    original=load({"base":(base,trend)},data,False)
    blocked=quarantined()
    params=profile()
    rows,calendar,trades=[],[],[]
    for slot in reversed(SLOTS):
        plan,bars=build(data,base,original,slot,blocked)
        for long in ([False] if slot==78 else [False,True]):
            groups=horizon(plan,long)
            for mode in MARKETS[:2]:
                executor=engine("stress" if mode.label=="thin" else "original",params,{},trend,[])
                for label,left in (("full",FIRST),("recent",SPLIT)):
                    key=[mode.label,label,slot,"close" if long else "four"]
                    stats,log=evaluate(groups,trend,bars,mode,left,right=LAST,
                                       size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                                       base_executor=executor,extra_executor=executor)
                    if stats[9] or stats[10] or any(r[5]>0 and r[4][:10]!=r[0] for r in log):
                        raise ValueError("Overlapping, unfinished or overnight positions")
                    weeks=list(attribution(log,left,LAST))
                    extra=[r for r in log if r[1] and r[5]>0]
                    wait=list(gaps(log))
                    rows.append([*key,stats[4],stats[5],stats[6],len(weeks),sum(r[1]!="idle" for r in weeks),
                                 sum(r[-2]>0 for r in weeks),sum(r[1]=="extra" for r in weeks),
                                 sum(r[1]=="extra" and r[-2]>0 for r in weeks),len(extra),
                                 sum(r[-1]>0 for r in extra),sum(r[6]=="stop" for r in extra),
                                 sum(r[2]>168 for r in wait),max(r[2] for r in wait)])
                    calendar.extend([*key,*r] for r in weeks)
                    trades.extend([*key,*r] for r in log)
                    print(*key,*(f"{v:+.3%}" for v in rows[-1][4:7]),rows[-1][9:],flush=True)
        save_csv(OUT/"summary.csv","market period slot hold cagr dd extra_net weeks active wins extra_weeks "
                 "extra_wins entries profitable stops gaps max_hours",rows)
        save_csv(OUT/"weeks.csv","market period slot hold monday kind main extra main_pnl extra_pnl pnl net",calendar)
        save_csv(OUT/"trades.csv","market period slot hold day extra pair entry sale paid reason unsold pnl",trades)


if __name__=="__main__":
    run()
