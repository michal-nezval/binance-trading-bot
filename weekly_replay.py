"""Weekly coverage and profits, including seven-day windows crossing UTC week boundaries."""
import csv
import math
from datetime import date
from dataclasses import replace

from adaptive_target import OUT as TARGET
from btc_lead_account import combine
from btc_response import OUT as RESPONSE
from daily_consistency import periods,series
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate
from exit_sensitivity import resample
from exits import MARKETS
from market import utc
from prior_size import sizing
from regime_test import FIRST,SPLIT,LAST,START,END
from report import save_csv
from response_account import compare,orders,take_profit
from response_check import validate
from rotation_data import panel
from rotation_run import load
from spot_archive import months
from strength_plan import generate,OUT as BASE
from weekly_policy import allowed

OUT=RESPONSE.parent.parent/"weekly"


def activity(log,left,right):
    first,end=[date.fromisoformat(utc(t)[:10]) for t in (left,right)]
    days=list(series([(date.fromisoformat(r[0]),r[5],r[-1]) for r in log],first,end))
    weeks=list(periods(days,"week"))
    active=[r for r in weeks if r[2]]
    longest=idle=windows=0
    for _,bought,_,_ in days:
        idle=0 if bought else idle+1
        longest=max(idle,longest)
        windows+=int(idle>=7)
    return [len(weeks),len(active),sum(r[-1]>0 for r in active),sum(r[-1]<0 for r in active),
            longest,windows,len(days)-6],weeks


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    signals,_=validate()
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    default=combine(base,evening,[],1)
    plans={rule:default for rule in ("selective","daily","sunday","rolling")}
    for key,entries in orders(signals,bars):
        if key in ("up","first"):
            plans[key]=plans[key+"_only"]=take_profit(combine(base,evening,entries,1))
    with (BASE/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"],"selective"):r for r in csv.DictReader(file)
              if r["basket"]=="main" and r["rule"]=="both"}
    with (TARGET/"summary.csv").open(encoding="utf-8") as file:
        refs.update({(r["market"],r["period"],"daily"):r for r in csv.DictReader(file) if r["rule"]=="60"})
    idx=resample(len(list(months(START,END))))
    rows,trades,calendar,stress=[],[],[],[]
    for mode in MARKETS[:2]:
        for label,left in (("full",FIRST),("recent",SPLIT)):
            history={}
            for name,plan in plans.items():
                parts=history[name]=[]
                stats,log=evaluate(plan,trend,bars,mode,left,parts=parts,
                                   size_rule=sizing("half_evening",set()),allow_extra=allowed(name))
                if stats[9] or stats[10] or stats[7]!=sum(left<=t<LAST for t in base):
                    raise ValueError("Missing or incomplete primary")
                if name in ("selective","daily"):
                    ref=refs[mode.label,label,name]
                    if not math.isclose(stats[3],float(ref["net"]),abs_tol=1e-9):
                        raise ValueError("Account mismatch "+name)
                coverage,weeks=activity(log,left,LAST)
                extra=[v for _,kind,v,n in parts if kind!="base" and n]
                rows.append([mode.label,label,name,*stats[:7],len(extra),sum(v>0 for v in extra),*coverage])
                print(mode.label,label,name,stats[0],coverage[:6],len(extra),
                      *(f"{v:+.3%}" for v in (stats[4],stats[5],stats[6])),flush=True)
                if label=="full":
                    kinds={d:k for d,k,v,n in parts if k!="base"}
                    trades.extend([mode.label,name,kinds[r[0]] if r[1] else "base",r[0],*r[2:]] for r in log)
                    calendar.extend([mode.label,name,*r] for r in weeks)
                    if name not in ("selective","daily"):
                        for control in ("selective","daily"):
                            stress.append([mode.label,name,control,*compare(history[control],parts,idx)])
    save_csv(OUT/"summary.csv","market period rule active wins losses net cagr dd extra_net extra_buys "
             "extra_wins weeks active_weeks win_weeks loss_weeks max_idle empty_windows windows",rows)
    save_csv(OUT/"weeks.csv","market rule monday sunday active_days winning_days net",calendar)
    save_csv(OUT/"trades.csv","market rule kind day pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"stress.csv","market rule control delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",stress)


if __name__=="__main__":
    run()
