"""Use verified second bars for the entry and minute bars with staged sales thereafter."""
import csv
import math
from pathlib import Path

from breadth import PERIODS
from exits import MARKETS
from market import utc
from report import save_csv
from rotation_data import panel
from rotation_run import load
from second_replay import Trial,simulate
import seconds
from spot_archive import DAY
from strength_plan import generate,OUT
from strength_size import raise_confirmed


def prepare(online=False):
    a=panel()
    plans={k[1]:v for k,v in generate(a).items() if k[0]=="main" and k[1] in ("fixed","both")}
    strict,confirmed=plans["both"]
    plans["strict_boost"]=(raise_confirmed(strict,confirmed),confirmed)
    bars=load(plans,a,False)
    needed={(o.pair,t):o for orders,_ in plans.values() for t,batch in orders.items() for o in batch}
    if online:
        seconds.download(list(needed.values()))
    ticks={}
    for key,o in needed.items():
        ticks[key]=seconds.load(o)
        seconds.reconcile(ticks[key],bars[key])
    print("Validated second windows",len(ticks),flush=True)
    return {rule:([(t,[(o,bars[o.pair,t],ticks[o.pair,t]) for o in batch])
                    for t,batch in orders.items()],trend) for rule,(orders,trend) in plans.items()}


def run(online=False):
    books=prepare(online)
    with Path("reports/shape/main/focus/seconds.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["volume"],r["period"]):r for r in csv.DictReader(file) if r["rule"]=="favor"}
    summary,ledger=[],[]
    for market in MARKETS[:2]:
        for side in (False,True):
            mode="side" if side else "total"
            cases=[("reference","fixed",Trial(10,60,side)),
                   ("previous","fixed",Trial(10,60,side,True)),
                   ("strict","both",Trial(10,60,side,True)),
                   ("strict_boost","strict_boost",Trial(10,60,side,True)),
                   ("long_boost","strict_boost",Trial(10,120,side,True))]
            cases.extend((name,"both",Trial(delay,length,side,True,guard))
                         for name,delay,length,guard in (
                             ("quick",10,15,"none"),("long",10,120,"none"),("late",40,60,"none"),
                             ("very_late",120,60,"none"),("control",12,60,"none"),
                             ("chase",12,60,"chase"),("fall",12,60,"fall"),("turn",12,60,"turn")))
            for name,rule,trial in cases:
                book,trend=books[rule]
                for period,left,right in PERIODS[1:]:
                    groups=[g for g in book if left<=g[0]<right]
                    stats,days,log=simulate(groups,trend,trial,market,cooldown=True)
                    cagr=(1+stats[1])**(365.2425*DAY/(right-left))-1
                    if name=="reference":
                        row=ref[market.label,mode,period]
                        if any(not math.isclose(x,float(row[k]),abs_tol=1e-10) for k,x in
                               zip("trades net dd ex3 unfinished filled cagr".split(),[*stats,cagr],strict=True)):
                            raise ValueError("Reference mismatch")
                    exnov=math.prod(1+x for d,x in days.items() if not d.startswith("2024-11"))-1
                    summary.append([market.label,mode,name,period,trial.delay,trial.duration,*stats,cagr,exnov])
                    if period=="full":
                        ledger.extend([market.label,mode,name,*r] for r in log)
                        print(market.label,mode,name,f"{cagr:+.2%} DD {stats[2]:.2%}",stats[4],flush=True)
    save_csv(OUT/"seconds.csv","market volume rule period delay duration trades net dd ex3 unfinished filled cagr "
             "net_omitting_nov24_daily_returns",summary)
    save_csv(OUT/"second_trades.csv","market volume rule planned_utc pair trend budget first_s last_s sale_s "
             "avg qty paid received reason unsold pnl",ledger)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
