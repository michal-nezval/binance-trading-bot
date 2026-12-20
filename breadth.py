"""Test confirmation of the frozen weekly leaders before allowing intraday exposure."""
import argparse
import csv
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from confirmation import measure, RULES
from exit_sensitivity import resample, sensitivity
from exits import BASKETS, WARM, END, MARKETS, Exit, simulate
from flow_screen import load_assets
from market import STEP, stamp, utc
from regime_minute import orders, combine
from regime_test import FIRST, LAST, SPLIT, ORIGIN, OUT as PRIOR, replay, entries
from report import save_csv
from spot_archive import DAY, months

OUT=Path("reports/breadth")
PERIODS=(("development",FIRST,SPLIT),("recent",SPLIT,LAST),("full",FIRST,LAST))


def history(name):
    path=Path(f"data/flow_{name}.npy")
    if not path.exists():
        return load_assets(BASKETS[name],WARM,END)
    return np.load(path,allow_pickle=False)[:,:,-((LAST-ORIGIN)//STEP):]


def qualify(data,assets,origin,states):
    selected={r:{} for r in RULES}
    evidence=[]
    for day,s in states.items():
        if not s.leaders:
            continue
        k=(day-origin)//STEP
        if day%DAY or k<8*96 or k>data.shape[-1]:
            raise ValueError("Window unavailable")
        closes=data[3][:,[k-97,k-1]]
        selected["original"][day]=s.leaders
        for asset in s.leaders:
            j=assets.index(asset)
            amounts=data[4,j,k-8*96:k].reshape(8,96).sum(axis=1)
            ev=measure(closes,amounts,data[5,j,k-96:k].sum())
            if ev is None:
                continue
            evidence.append([utc(day)[:10],asset,ev.advancing,ev.size,ev.volume_ratio,ev.taker_share])
            for rule in RULES[1:]:
                if ev.accepts(rule):
                    selected[rule].setdefault(day,[]).append(asset)
    return selected,evidence


def filtered(mom,allowed):
    # Freeze choice before the 00:15 liquidity check. An unfillable trend
    # order never re-enables a later reversal that day.
    return {d:[o for o in mom[d] if o.pair[:-4] in assets] for d,assets in allowed.items()}


def screen():
    result=[]
    for name,assets in BASKETS.items():
        a=history(name)
        if name=="main":
            btc=a[3,0]
        states,rev,mom=entries(a,assets,btc)
        if [o for g in mom.values() for o in g]!=orders(PRIOR/name/"orders.csv"):
            raise ValueError("Changed original order list")
        allowed,ev=qualify(a,assets,ORIGIN,states)
        save_csv(OUT/f"{name}.csv","date asset advances size turnover_ratio taker_share",ev)
        for rule,days in allowed.items():
            trial=filtered(mom,days)
            for period,left,right in PERIODS:
                stats,_,_=replay(a,assets,rev,trial,left,right)
                result.append([name,period,rule,len([d for d in trial if left<=d<right]),*stats])
            print(name,rule,*(f"{r[7]:+.2%}" for r in result[-3:]),
                  f"DD {stats[4]:.2%}",f"ex3 {stats[5]:+.2%}",flush=True)
    save_csv(OUT/"screen.csv","basket period rule trend_days trades days net cagr dd15m ex3",result)


def extra_year():
    origin=stamp("2021-01-01")
    first=stamp("2021-02-01")
    result=[]
    for name in ("main","control"):
        assets=BASKETS[name]
        path=Path(f"data/flow_{name}.npy")
        a=(np.load(path,allow_pickle=False)[:,:,:365*96] if path.exists()
           else load_assets(assets,"2021-01","2022-01"))
        if name=="main":
            btc=a[3,0]
        states,rev,mom=entries(a,assets,btc,origin,first,FIRST)
        allowed,_=qualify(a,assets,origin,states)
        for rule in ("original","volume"):
            trial=filtered(mom,allowed[rule])
            stats,_,_=replay(a,assets,rev,trial,first,FIRST,origin=origin)
            result.append([name,rule,len(trial),*stats])
            print(name,rule,len(trial),stats[0],*(f"{x:+.2%}" for x in stats[2:]))
    save_csv(OUT/"2021.csv","basket rule trend_days trades days net cagr dd15m ex3",result)


def compose(rev,leaders,allowed,weight):
    trend=[]
    for t,batch in leaders:
        assets=allowed.get(t//DAY*DAY,())
        chosen=[(replace(o,weight=weight),bars) for o,bars in batch if o.pair[:-4] in assets]
        if chosen:
            if len(chosen)>2 or len(chosen)*weight>.60:
                raise ValueError("Exceeded trend allocation")
            trend.append((t,chosen))
    combined=combine(rev,trend,{d//DAY for d in allowed})
    return combined,{t:Exit("day",hold=1440) for t,_ in trend}


def verify(name):
    import early
    import execution_stress
    from regime_test import schedule
    if name=="early":
        from spot_archive import EARLY as assets
        groups,selected,a=early.generate()
        rev,leaders=early.prepare(groups)
        origin,periods,source=early.ORIGIN,early.PERIODS,early.OUT
    else:
        assets=BASKETS[name]
        a=history(name)
        rev,leaders,selected=execution_stress.original()
        origin,periods,source=ORIGIN,PERIODS,PRIOR/name
    with (source/"execution.csv").open(encoding="utf-8") as file:
        expected={r["market"]:r for r in csv.DictReader(file)
                  if r["model"]=="switch" and r["period"]=="full"}
    states=schedule(a,assets,a[3,0],origin,periods[-1][1],periods[-1][2])
    candidates,_=qualify(a,assets,origin,states)
    if selected!={d//DAY for d in candidates["original"]}:
        raise ValueError("Different trend days")
    results=[]
    daily=[]
    for rule in RULES:
        for weight in ((.20,.30) if rule in ("original","breadth") else (.20,)):
            combined,exits=compose(rev,leaders,candidates[rule],weight)
            for market in MARKETS:
                for period,left,right in periods:
                    subset=[g for g in combined if left<=g[0]<right]
                    row,log,days=simulate(subset,Exit("time"),market,overrides=exits)
                    row[5]=(1+row[4])**(365.2425*DAY/(right-left))-1
                    results.append([period,rule,weight,market.label,*row[2:]])
                    if period=="full":
                        if rule=="original" and weight==.20:
                            for k,x in (("net",row[4]),("minute_dd",row[6]),("trades",row[2])):
                                if not math.isclose(x,float(expected[market.label][k]),abs_tol=1e-10):
                                    raise ValueError("Original account changed")
                        daily.extend([rule,weight,market.label,d,x] for d,x in days.items())
                        print(name,rule,weight,market.label,row[2],*(f"{x:+.2%}" for x in row[5:8]),flush=True)
    save_csv(OUT/f"minutes_{name}.csv",
             "period rule weight market trades days net cagr minute_dd ex3 unfinished",results)
    save_csv(OUT/f"returns_{name}.csv","rule weight market date return",daily)
    comparison(name)


def comparison(name):
    start,end=("2019-01","2021-01") if name=="early" else ("2022-01",END)
    length=(stamp(end+"-01")-stamp(start+"-01"))//DAY
    samples=resample(len(list(months(start,end))))
    with (OUT/f"returns_{name}.csv").open(encoding="utf-8") as f:
        rows=list(csv.DictReader(f))
    result=[]
    for market in MARKETS:
        def series(rule):
            return {r["date"]:float(r["return"]) for r in rows if r["rule"]==rule
                    and r["market"]==market.label and float(r["weight"])==.20}
        a,b=series("original"),series("volume")
        dates=sorted(set(a)|set(b))
        diff=sensitivity({d:a.get(d,0.) for d in dates},{d:b.get(d,0.) for d in dates},
                         samples,start=start,end=end,days=length)
        result.append([market.label,*diff])
    save_csv(OUT/f"paired_{name}.csv",
             "market cagr_difference difference_p05 difference_p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             result)


if __name__=="__main__":
    OUT.mkdir(exist_ok=True,parents=True)
    parser=argparse.ArgumentParser()
    parser.add_argument("--minutes",choices=("main","early"))
    parser.add_argument("--extra-year",action="store_true")
    args=parser.parse_args()
    if args.extra_year:
        extra_year()
    elif args.minutes:
        verify(args.minutes)
    else:
        screen()
