"""Compare ordinary 19:30 selection to waiting for the last eligible reversal signal."""
import csv
import math
from dataclasses import replace

from daily_fit import OUT
from daily_frequency import extra_orders,merge,window
from daily_policy import EVENING_WEIGHT,TAKE
from daily_target import metrics
from exits import Exit,MARKETS
from market import utc
from regime_test import FIRST,LAST,SPLIT
from report import save_csv
from risk_replay import replay
from rotation_data import panel
from rotation_run import load
from strength_plan import generate


def run():
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    with (OUT/"targets.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"]):r for r in csv.DictReader(file)
              if r["rule"]=="evening" and float(r["target"])==TAKE}
    results=[]
    ledger=[]
    for slot in (78,90):
        extra=(replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard",slot=slot))
        orders,added=merge(base,extra)
        displaced=set(base)-set(orders)
        if slot==90 and displaced:
            raise ValueError("A late selection suppressed an original signal")
        dates={utc(t)[:10] for t in added}
        for t in sorted(added):
            o,=orders[t]
            bars[o.pair,t]=window(o,data)
        book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
        overrides={**trend,**{t:Exit("extra",lead=30,target=TAKE) for t in added}}
        for market in MARKETS[:2]:
            for label,start in (("full",FIRST),("recent",SPLIT)):
                stats,days,_,trades=replay(book,overrides,"stopped",market,start,LAST,
                                           reversal=Exit("time",lead=30))
                active=len({r[1][:10] for r in trades if r[3]>0})
                ex={d:v for d,v in days.items() if d in dates}
                core={d:v for d,v in days.items() if d not in dates}
                wins,losses,net,*_=metrics(days)
                bonus=metrics(ex)[2]
                main=metrics(core)[2]
                if not math.isclose((1+main)*(1+bonus),1+stats[2],abs_tol=1e-10):
                    raise ValueError("Separate returns do not reproduce the combined account")
                if slot==78:
                    ref=refs[market.label,label]
                    if not math.isclose(float(ref["net"]),net,abs_tol=1e-10):
                        raise ValueError("Daily account reference mismatch")
                n=sum(start<=t<LAST for t in displaced)
                results.append([slot,market.label,label,n,active,wins,losses,net,stats[3],stats[4],
                                stats[6],main,bonus,math.prod(1+x for x in sorted(days.values())[:-3])-1])
                if label=="full":
                    ledger.extend([slot,market.label,d,int(d in dates),r] for d,r in days.items())
                print(slot,market.label,label,n,active,wins,*(f"{v:+.2%}" for v in
                      (stats[3],stats[4],bonus)),flush=True)
    save_csv(OUT/"priority.csv","slot market period displaced active wins losses net cagr dd "
             "unfinished original_net extra_net ex3",results)
    save_csv(OUT/"priority_days.csv","slot market day extra net",ledger)


if __name__=="__main__":
    run()
