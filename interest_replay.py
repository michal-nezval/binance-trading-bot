"""Portfolio impact of the frozen OI filter, preserving the daily fallback and primary priority."""
import argparse
import csv
import math
from dataclasses import replace

from btc_lead_account import combine
from btc_lead_delay import calendar
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate
from exit_sensitivity import resample,sensitivity
from exits import MARKETS
from interest_screen import cases,OUT
from premium_combined import paired
from prior_size import sizing
from regime_test import FIRST,SPLIT,START,END
from report import save_csv
from rotation_data import panel
from rotation_run import load
from selloff_replay import OUT as REF
from spot_archive import DAY,months
from strength_plan import generate


def variants(base,evening,orders,delay):
    yield "original",combine(base,evening,[],delay)
    for name,key in (("immediate",("before","all")),("wait",("after5","all")),
                     ("filter",("after5","down")),("late",("after10","down"))):
        chosen=orders[key]
        if name=="filter":
            # Same dates as the accepted signals. Remove the fallback even when the
            # isolated impulse is disabled so that only its own contribution remains.
            days={o.time//DAY for o in chosen}
            yield "skip",combine(base,[o for o in evening if o.time//DAY not in days],[],delay)
        yield name,combine(base,evening,chosen,delay)


def run(level=.01):
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    orders=cases(data,bars,level)
    with (REF/"size.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="half_evening"}
    idx=resample(len(list(months(START,END))))
    rows,trades,changes,days=[],[],[],[]
    for market in MARKETS[:2]:
        plans=dict(variants(base,evening,orders,market.delay))
        for label,left in (("full",FIRST),("recent",SPLIT)):
            history={}
            for name,plan in plans.items():
                parts=history[name]=[]
                result,log=evaluate(plan,trend,bars,market,left,parts=parts,size_rule=sizing("half_evening",set()))
                if name=="original":
                    ref=refs[label,market.label]
                    for j,k in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[j],float(ref[k]),abs_tol=1e-9):
                            raise ValueError("Account 16 mismatch "+k)
                if result[9] or result[10]:
                    raise ValueError("Unsettled order or missed primary")
                extra=[v for d,k,v,n in parts if k=="impulse" and n]
                isolated=math.prod(1+x for x in extra)-1
                ex3=math.prod(1+x for x in sorted(extra)[:-3])-1
                delta,robust=paired(history["original"],parts)
                vs_skip,safe=paired(history["skip"],parts) if name=="filter" else (None,None)
                keys=[market.label,label,name]
                rows.append([*keys,*result[:6],len(extra),sum(x>0 for x in extra),isolated,ex3,
                             delta,robust,vs_skip,safe])
                print(*keys,*result[:2],len(extra),sum(x>0 for x in extra),
                      *(f"{v:+.3%}" for v in (result[4],result[5],isolated,ex3,delta,robust)),flush=True)
                if label!="full":
                    continue
                days.extend([market.label,name,*r] for r in parts)
                kinds={d:k for d,k,_,_ in parts if k!="base"}
                trades.extend([market.label,name,d,kinds[d] if extra_flag else "base",*r]
                              for d,extra_flag,*r in log)
                if name=="filter":
                    for other in ("original","immediate","wait","skip"):
                        a,b=calendar(history[other]),calendar(parts)
                        dates=sorted(a.keys()|b.keys())
                        changes.append([market.label,other,*sensitivity(
                            {d:a.get(d,0.) for d in dates},{d:b.get(d,0.) for d in dates},idx)])
    save_csv(OUT/f"combined-{level:g}.csv","market period rule active wins losses net cagr dd impulses "
             "impulse_wins isolated isolated_ex3 relative relative_ex3 vs_skip vs_skip_ex3",rows)
    save_csv(OUT/f"ledger-{level:g}.csv","market rule day kind pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/f"calendar-{level:g}.csv","market rule day kind gain count",days)
    save_csv(OUT/f"sensitivity-{level:g}.csv","market reference delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",changes)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--level",type=float,choices=(.005,.01),default=.01)
    run(p.parse_args().level)
