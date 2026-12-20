"""Vary only the evening stop of account 14. Keep primary trades at their original 8% stop."""
import argparse
import math
import csv
from dataclasses import replace

from daily_fit import OUT
from daily_frequency import extra_orders,window
from daily_policy import TAKE,EVENING_WEIGHT
from daily_switch import evaluate,schedule
from december_check import book as december_book,prices as december_prices,BOUNDARY,END
from exits import Exit,MARKETS
from regime_test import FIRST,SPLIT
from report import save_csv
from risk_replay import replay
from rotation_data import panel
from rotation_run import load
from strength_plan import generate

STOPS=(.08,.02,.01,TAKE)


def run(separate=False):
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    december=december_book(december_prices(False),False)
    with (OUT/"switch.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["switch"]=="1"}
    rows,trades,stress=[],[],[]
    for stop in STOPS:
        rule=Exit("extra",lead=30,target=TAKE,stop=stop)
        plan=list(schedule(base,evening,True,policies={o.time:rule for o in evening}))
        for market in MARKETS[:2]:
            stats,days,_,log=replay(december,{},"stopped",market,BOUNDARY,END,reversal=rule)
            stress.append([stop,market.label,stats[0],sum(d>0 for d in days.values()),stats[2],
                           stats[4],min(days.values()),sum(r[7]=="stop" for r in log)])
            for label,start in (("full",FIRST),("recent",SPLIT)):
                parts=[]
                result,ledger=evaluate(plan,trend,bars,market,start,parts=parts,separate=separate)
                if stop==.08 and not separate:
                    check=ref[market.label,label]
                    if not math.isclose(result[3],float(check["net"]),abs_tol=1e-10):
                        raise ValueError("Reference changed")
                extra=[v for _,k,v,count in parts if k=="extra" and count]
                if not math.isclose(math.prod(1+x for x in extra)-1,result[6],abs_tol=1e-10):
                    raise ValueError("Evening attribution mismatch")
                hits=sum(r[1] and r[6]=="stop" for r in ledger)
                rows.append([stop,market.label,label,*result[:7],len(extra),sum(v>0 for v in extra),
                             hits,min(extra),math.prod(1+x for x in sorted(extra)[:-3])-1,result[10]])
                if label=="full":
                    trades.extend([stop,market.label,*r] for r in ledger if r[1])
                print(stop,market.label,label,result[1],hits,
                      *(f"{v:+.3%}" for v in (*result[4:7],min(extra))),flush=True)
    folder=OUT/"separate" if separate else OUT
    folder.mkdir(exist_ok=True,parents=True)
    save_csv(folder/"stops.csv","stop market period active wins losses net cagr dd extra_net extra_days "
             "extra_wins stop_hits worst_extra extra_ex3 unfinished",rows)
    save_csv(folder/"stop_trades.csv","stop market day extra pair entry_utc last_sale_utc paid reason residual pnl",trades)
    if not separate:
        save_csv(OUT/"december/stops.csv","stop market active wins net dd worst stop_hits",stress)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--separate",action="store_true")
    run(parser.parse_args().separate)
