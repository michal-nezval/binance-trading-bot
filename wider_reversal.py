"""First intraday reversal across independent eight-pair groups, ahead of the evening entry."""
import argparse
import csv
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from btc_lead_delay import calendar
from daily_frequency import extra_orders,window
from daily_policy import EVENING,EVENING_WEIGHT
from daily_switch import schedule,evaluate
from exit_sensitivity import resample,sensitivity
from exits import Exit,MARKETS,Order
from market import STEP,utc
from premium_combined import paired
from regime_test import FIRST,SPLIT,LAST,ORIGIN,START,END
from report import save_csv
from rotation_data import panel,POOL
from rotation_run import load
from selloff_replay import OUT as REF
from spot_archive import ASSETS,CONTROL,HOLDOUT,BLIND,DAY,months
from strength_plan import generate,sized
from walkforward import candidates

OUT=Path("reports/daily/wider-reversal")
GROUPS={"control":CONTROL,"holdout":HOLDOUT,"fourth":BLIND}


def detect(data,assets):
    a=data[:6,[POOL.index(s) for s in assets]]
    events=candidates(a)
    first={}
    for k,j in zip(events.time[events.peer],events.asset[events.peer],strict=True):
        t=ORIGIN+(int(k)+2)*STEP
        if not FIRST<=t<LAST or t%DAY>EVENING+STEP:
            continue
        day=t//DAY
        if day in first and t!=first[day][0].time:
            continue
        # Capacity becomes known one full quarter AFTER selection. Even a failed
        # fill uses the day's opportunity, with no switch to a later group.
        cap=min(.01*np.quantile(a[4,j,k-95:k+1],.25),.02*a[4,j,k+1]/15)
        if not 0<=cap<math.inf:
            raise ValueError("Invalid reversal turnover")
        first.setdefault(day,[]).append(Order(assets[j]+"USDT",t,float(a[0,j,k+2]),float(cap),.20))
    return first


def combine(groups):
    result={}
    for group in groups:
        for day,orders in group.items():
            t=orders[0].time
            if t//DAY!=day or t%DAY>EVENING+STEP or any(o.time!=t for o in orders):
                raise ValueError("Mismatched reversal signals")
            if day not in result or result[day][0].time>t:
                result[day]=list(orders)
            elif result[day][0].time==t:
                result[day].extend(orders)
    return result


def build(data,groups):
    signals={}
    for orders in combine(groups).values():
        batch=sized(data,orders,False)
        if not batch or len(batch)!=len(orders):
            raise ValueError("Incomplete RSI history")
        signals[batch[0].time]=batch
    return signals


def plan_for(base,evening,signals,*,small=False):
    policy={t:Exit("wider",lead=30) for t in signals}
    additions=[batch[0] for batch in signals.values()]
    for session in schedule(base,additions+evening,True,policies=policy):
        t,batch,rule=session[0]
        if rule is not None and rule.name=="wider":
            batch=signals[t]
            if small:
                batch=[replace(o,weight=EVENING_WEIGHT*.5/len(batch)) for o in batch]
            session[0]=t,batch,rule
        yield session


def size(o,extra,n):
    return o.weight*.5 if extra and o.pair[:-4] in ASSETS else o.weight


def exit_cap(data,o,rule):
    """Reserve enough turnover for five or thirty minutes at 0.5% participation."""
    if rule=="five":
        return o.capacity/6
    if rule!="quiet":
        raise ValueError("Invalid exit capacity")
    k=(o.time-ORIGIN)//STEP-1
    prior=data[4,POOL.index(o.pair[:-4]),k-96:k]
    if k<96 or not np.isfinite(prior).all() or np.any(prior<0):
        raise ValueError("Missing prior turnover")
    return min(o.capacity,.005*float(np.min(prior[:-1]+prior[1:])))


def run(download=False):
    OUT.mkdir(exist_ok=True,parents=True)
    data=panel()
    base,trend=generate(data)["main","both"]
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    groups={name:detect(data,pool) for name,pool in GROUPS.items()}
    signals={"original":{},**{name:build(data,[g]) for name,g in groups.items()},
             "all":build(data,groups.values())}
    plans={k:list(plan_for(base,evening,v)) for k,v in signals.items()}
    plans["small"]=list(plan_for(base,evening,signals["all"],small=True))
    for rule in ("five","quiet"):
        limited={t:[replace(o,capacity=exit_cap(data,o,rule)) for o in batch]
                 for t,batch in signals["all"].items()}
        plans[rule]=list(plan_for(base,evening,limited))
    flagged={t//DAY for t in signals["all"]}
    plans["skip"]=list(plan_for(base,[o for o in evening if o.time//DAY not in flagged],{}))
    active={k:({t:batch for session in plan for t,batch,p in session
                if p and p.name=="wider"},{}) for k,plan in plans.items()}
    bars=load({"base":(base,trend),**active},data,download)
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    with (REF/"size.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="half_evening"}
    idx=resample(len(list(months(START,END))))
    rows,trades,changes,days=[],[],[],[]
    for label,left in (("full",FIRST),("recent",SPLIT)):
        for market in MARKETS[:2]:
            for rule,plan in plans.items():
                parts=[]
                result,log=evaluate(plan,trend,bars,market,left,parts=parts,size_rule=size)
                if rule=="original":
                    baseline=parts
                    for j,key in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[j],float(refs[label,market.label][key]),abs_tol=1e-9):
                            raise ValueError("Account 16 mismatch "+key)
                delta,robust=paired(baseline,parts)
                new=[v for d,k,v,n in parts if k=="wider" and n]
                isolated=math.prod(1+x for x in new)-1
                no3=math.prod(1+x for x in sorted(new)[:-3])-1
                keys=[label,market.label,rule]
                rows.append([*keys,*result[:6],len(new),sum(v>0 for v in new),isolated,no3,delta,robust,
                             *result[7:11]])
                print(*keys,*result[:2],len(new),sum(v>0 for v in new),
                      *(f"{v:+.3%}" for v in (result[4],result[5],isolated,no3,delta,robust)),
                      "blocked/unfinished",*result[9:11],flush=True)
                if label!="full":
                    continue
                days.extend([market.label,rule,*r] for r in parts)
                for d,extra,pair,*rest in log:
                    kind="base" if not extra else "extra" if pair[:-4] in ASSETS else "wider"
                    trades.append([market.label,rule,d,kind,pair,*rest])
                a,b=calendar(baseline),calendar(parts)
                dates=sorted(a.keys()|b.keys())
                effect=sensitivity({d:a.get(d,0.) for d in dates},{d:b.get(d,0.) for d in dates},idx)
                changes.append([market.label,rule,*effect])
    save_csv(OUT/"summary.csv","period market rule active wins losses net cagr dd new_days new_wins "
             "new_net new_ex3 relative relative_ex3 primary switches blocked unfinished",rows)
    save_csv(OUT/"sensitivity.csv","market rule delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",changes)
    save_csv(OUT/"trades.csv","market rule day kind pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"days.csv","market rule day kind gain count",days)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    run(p.parse_args().download)
