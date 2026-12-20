"""Measure the gap between minute-bar execution and the weekly paper account's stop logic."""
import csv
import math
from dataclasses import replace

import numpy as np

from daily_switch import evaluate
from exit_sensitivity import resample
from exits import MARKETS,simulate
from market import utc
from prior_size import sizing
from regime_test import FIRST,LAST,SPLIT,START,END
from report import save_csv
from response_account import compare
from spot_archive import months
from weekly_policy import allowed
from weekly_replay import activity,OUT as WEEKLY
from weekly_windows import inputs,gaps

OUT=WEEKLY/"execution"
CASES=("reference","buffer","observed","both","first","last")


def quote_lows(bars):
    """Approximate first-quarter bid samples by completed minute closes, preserving prices and volume."""
    data=np.array(bars,copy=True,dtype=float)
    if data.ndim!=2 or len(data)<15 or data.shape[1]!=8:
        raise ValueError("Invalid minute series")
    data[:15,2]=data[:15,3]
    return data


def adapt(policy,market,key):
    if key not in CASES or policy.retry or policy.entry_wait or policy.add:
        raise ValueError("Expected standard weekly order")
    if key in ("buffer","both","first","last"):
        distance=1-(1+market.slip)*(1-policy.stop)
        if not 0<distance<1:
            raise ValueError("Invalid buffered stop")
        policy=replace(policy,stop=distance)
    if key in ("first","last"):
        market=replace(market,delay=0 if key=="first" else 2)
    return policy,market


def executor(key):
    def execute(groups,policy,market,**kwargs):
        policy,market=adapt(policy,market,key)
        if key in ("observed","both","first","last"):
            groups=[(t,[(o,quote_lows(bars)) for o,bars in batch]) for t,batch in groups]
        return simulate(groups,policy,market,**kwargs)
    return execute


def transitions(before,after):
    """One position per (day, sleeve, symbol). Keep missing and failed buys visible."""
    def index(rows):
        keyed={tuple(r[:3]):r for r in rows}
        if len(keyed)!=len(rows):
            raise ValueError("Duplicate account entry")
        return keyed
    a,b=index(before),index(after)
    for k in sorted(a.keys()|b.keys()):
        x,y=a.get(k),b.get(k)
        old,new=(r[6] if r else "absent" for r in (x,y))
        if old!=new or (x and y and x[4]!=y[4]):
            yield [*k,old,new,x[4] if x else "",y[4] if y else "",
                   x[5] if x else 0.,y[5] if y else 0.,x[-1] if x else 0.,y[-1] if y else 0.]


def reference():
    with (WEEKLY/"opportunity/trades.csv").open(encoding="utf-8") as file:
        return {(r["market"],r["day"],r["kind"],r["pair"]):r for r in csv.DictReader(file)
                if r["period"]=="full" and r["rule"]=="reserve" and r["market"]!="late"}


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    refs=reference()
    plan,trend,bars=inputs()
    idx=resample(len(list(months(START,END))))
    rows,trades,changes,stress=[],[],[],[]
    for mode in MARKETS[:2]:
        for label,left in (("full",FIRST),("recent",SPLIT)):
            for key in CASES:
                parts=[]
                execute=executor(key)
                result,log=evaluate(plan,trend,bars,mode,left,right=LAST,size_rule=sizing("half_evening",set()),
                                    allow_extra=allowed("reserve"),base_executor=execute,extra_executor=execute,
                                    parts=parts)
                if result[9] or result[10]:
                    raise ValueError("Blocked or unfinished trade")
                if key=="reference":
                    baseline,original=parts,log
                    if label=="full":
                        for d,extra,pair,entry,last,paid,reason,_,pnl in log:
                            ref=refs.pop((mode.label,d,"extra" if extra else "base",pair))
                            if ([entry,last,reason]!=[ref["entry_utc"],ref["last_sale_utc"],ref["reason"]]
                                    or not math.isclose(paid,float(ref["paid"]),abs_tol=1e-8)
                                    or not math.isclose(pnl,float(ref["pnl"]),abs_tol=1e-8)):
                                raise ValueError("Account 19 execution changed")
                diff=list(transitions(original,log))
                coverage,_=activity(log,left,LAST)
                stops=[r for r in log if r[6]=="stop"]
                rows.append([mode.label,label,key,*result[:7],coverage[1],coverage[2],len(stops),
                             math.fsum(r[-1] for r in stops),len(diff),sum(r[3]!=r[4] for r in diff),
                             max(h for _,_,h in gaps(log))])
                if label=="full":
                    trades.extend([mode.label,key,*r] for r in log)
                    changes.extend([mode.label,key,*r] for r in diff)
                    stress.append([mode.label,key,*compare(baseline,parts,idx)])
                print(mode.label,label,key,len(stops),len(diff),coverage[2],
                      *(f"{v:+.3%}" for v in result[4:7]),flush=True)
    if refs:
        raise ValueError("Missing original entries")
    save_csv(OUT/"summary.csv","market period rule active wins losses net cagr dd extra_net active_weeks win_weeks "
             "stops stop_usdt changes changed_reason max_hours",rows)
    save_csv(OUT/"trades.csv","market rule day extra pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"changes.csv","market rule day extra pair previous current previous_sale new_sale "
             "old_cost new_cost old_net new_net",changes)
    save_csv(OUT/"risk.csv","market rule delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",stress)


if __name__=="__main__":
    run()
