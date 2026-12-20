"""Replay the first qualifying intraday forecast and separate forced trades from strong signals."""
import csv
import math
from dataclasses import replace

import numpy as np

from daily_fit import OUT
from daily_frequency import merge,window
from daily_policy import HURDLE,signal
from exits import MARKETS,Order
from market import STEP,utc
from minute_audit import timestamp
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from rotation_run import load
from spot_archive import DAY
from strength_plan import generate,OUT as BASE
from strength_replay import simulate


def forecast_orders(a):
    seen=set()
    with (OUT/"decisions.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            t=timestamp(r["decision_utc"])
            day=t//DAY
            score=float(r["forecast"])
            if t<timestamp(r["fitted_before_utc"]) or signal(t,score)!=bool(int(r["eligible"])):
                raise ValueError("Invalid daily decision")
            if day in seen or not signal(t,score):
                continue
            seen.add(day)
            k=(t-ORIGIN)//STEP
            j=POOL.index(r["symbol"])
            # The reserve is frozen when the signal is observed. The next bar caps the entry only.
            cap=min(.01*np.quantile(a[4,j,k-97:k-1],.25),.02*a[4,j,k]/15)
            if not np.isfinite(cap):
                raise ValueError("Invalid capacity")
            yield Order(r["symbol"]+"USDT",t+STEP,float(a[0,j,k+1]),float(cap),.1),score


def distribution(days):
    values=list(days.values())
    return [sum(x>0 for x in values),sum(x<0 for x in values),math.prod(1+x for x in values)-1]


def run():
    a=panel()
    base,trend=generate(a)["main","both"]
    bars=load({"base":(base,trend)},a,False)
    forecast=list(forecast_orders(a))
    for o,_ in forecast:
        bars[o.pair,o.time]=window(o,a)
    print(len(forecast),"daily forecasts verified",flush=True)
    low={utc(o.time)[:10] for o,x in forecast if x<=HURDLE}
    small=[replace(o,weight=.025 if x<=HURDLE else .1) for o,x in forecast]
    fixed=[o for o,_ in forecast]
    high=[o for o,x in forecast if x>HURDLE]
    cases={"base":(base,trend,set())}
    for rule,extras in (("flat",fixed),("scaled",small),("high",high)):
        alone={o.time:[o] for o in extras}
        cases[rule]=(alone,{},set(alone))
        combined,added=merge(base,extras)
        cases[rule+"_plus"]=(combined,trend,added)
    with (BASE/"summary.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["period"]):r for r in csv.DictReader(file)
             if r["basket"]=="main" and r["rule"]=="both"}
    rows,daily,annual=[],[],[]
    for name,(orders,overrides,added) in cases.items():
        extra_days={utc(t)[:10] for t in added}
        for market in MARKETS[:2]:
            for label,start in (("full",FIRST),("recent",SPLIT)):
                stats,days,_,trades=simulate(orders,overrides,bars,market,(label,start,LAST))
                if name=="base" and not math.isclose(stats[3],float(ref[market.label,label]["cagr"]),abs_tol=1e-10):
                    raise ValueError("Account 11 benchmark mismatch")
                def kind(d):
                    return "base" if d not in extra_days else "last" if d in low else "high"
                wins,losses,net=distribution(days)
                if not math.isclose(net,stats[2],abs_tol=1e-10):
                    raise ValueError("Daily returns disagree with ledger")
                parts=[v for group in ("base","high","last") for v in
                       distribution({d:x for d,x in days.items() if kind(d)==group})]
                active=len({r[1][:10] for r in trades if r[3]>0})
                rows.append([name,market.label,label,(LAST-start)//DAY,active,wins,losses,*stats[2:7],*parts])
                if label=="full":
                    daily.extend([name,market.label,d,kind(d),v] for d,v in days.items())
                    print(name,market.label,active,wins,losses,*(f"{x:+.2%}" for x in stats[3:5]),
                          "unfinished",stats[6],flush=True)
                    for y in range(2022,2027):
                        annual.append([name,market.label,y,*distribution(
                            {d:v for d,v in days.items() if d.startswith(str(y))})])
    save_csv(OUT/"summary.csv","rule market period calendar active wins losses net cagr dd ex3 unfinished "
             "base_wins base_losses base_net high_wins high_losses high_net last_wins last_losses last_net",rows)
    save_csv(OUT/"daily.csv","rule market day kind net",daily)
    save_csv(OUT/"years.csv","rule market year wins losses net",annual)


if __name__=="__main__":
    run()
