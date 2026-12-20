"""Matched alternatives for the first BTC selloff, preserving the original primary trades."""
import csv
import math
from dataclasses import replace

import numpy as np

from btc_lead import execution_bars
from btc_lead_account import combine
from btc_lead_delay import ROOT,calendar
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate
from exit_sensitivity import resample,sensitivity
from exits import MARKETS,Order,START,END
from market import STEP,stamp,utc
from premium_combined import paired
from regime_minute import month
from regime_test import FIRST,SPLIT,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from rotation_run import load
from selloff_turn import RULES,MINUTE,decisions
from spot_archive import DAY,months
from strength_plan import generate

OUT=ROOT/"turn"


def select(day,d,asset,btc,coin,volume,bars):
    result={}
    for rule,when in decisions(btc[:,[3,5,7]],coin[:,[3,5,7]],d).items():
        k=96+when//15
        prev=volume[k-96:k]
        if len(prev)!=96 or not np.isfinite(prev).all():
            raise ValueError("Missing preceding day for liquidity limit")
        cap=min(.01*np.quantile(prev,.25),.02*prev[-1]/15)
        t=day+when*MINUTE
        series=execution_bars(coin,when)
        order=Order(asset+"USDT",t,float(series[0,0]),float(cap),EVENING_WEIGHT)
        # A coincident primary always has priority and must retain its entire price history.
        bars.setdefault((order.pair,t),series)
        result[rule]=order
    return result


def plans(data,bars):
    orders={k:[] for k in RULES}
    log=[]
    with (ROOT/"signals.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if not (r["rule"]=="flow" and float(r["threshold"])==.01 and
                    r["rank"]=="1" and float(r["lag"])>0):
                continue
            time=r["decision_utc"]
            day=stamp(time[:10])
            minute=int(time[11:13])*60+int(time[14:16])
            symbol=r["asset"]
            offset=(day-stamp(time[:7]+"-01"))//MINUTE
            btc,coin=(month(a,time[:7])[offset:offset+1440] for a in ("BTC",symbol))
            k=(day-ORIGIN)//STEP
            volume=data[4,POOL.index(symbol),k-96:k+96]
            selected=select(day,minute,symbol,btc,coin,volume,bars)
            if not math.isclose(selected["direct"].capacity,float(r["capacity"]),abs_tol=1e-8):
                raise ValueError("Changed original budget")
            for name,o in selected.items():
                orders[name].append(o)
                log.append([time,symbol,name,utc(o.time),(o.time-day)//MINUTE-minute,o.capacity])
    save_csv(OUT/"signals.csv","selloff_utc asset rule decision_utc wait_min capacity",log)
    return orders


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    cases=plans(data,bars)
    # All alternatives know at the selloff that the evening trade is cancelled.
    # No later confirmation or outcome is needed to decide whether to skip it.
    skip={o.time//DAY for o in cases["direct"]}
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard") if o.time//DAY not in skip]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    refs={}
    for key,path in (("skip","control.csv"),("direct","combined.csv")):
        with (ROOT/path).open(encoding="utf-8") as file:
            refs.update({(key,r["market"],r["period"]):r for r in csv.DictReader(file) if r["rule"]=="oversold"})
    idx=resample(len(list(months(START,END))))
    rows,trades,changes=[],[],[]
    for mode in MARKETS[:2]:
        for label,left in (("full",FIRST),("recent",SPLIT)):
            history={}
            for rule,extra in cases.items():
                parts=history[rule]=[]
                plan=combine(base,evening,extra,mode.delay)
                result,log=evaluate(plan,trend,bars,mode,left,parts=parts)
                if rule in ("skip","direct"):
                    ref=refs[rule,mode.label,label]
                    for j,k in enumerate(("active","wins","losses","net","cagr","dd")):
                        if not math.isclose(result[j],float(ref[k]),abs_tol=1e-9):
                            raise ValueError("Changed reference "+rule+" "+k)
                if result[9] or result[10]:
                    raise ValueError("Unsettled order or missed primary")
                added=[v for _,kind,v,n in parts if kind=="impulse" and n]
                isolated=math.prod(1+x for x in added)-1
                delta,robust=paired(history["skip"],parts)
                relative,ex3=paired(history["direct"],parts) if rule!="skip" else (None,None)
                keys=[mode.label,label,rule]
                rows.append([*keys,*result[:6],len(added),sum(v>0 for v in added),isolated,
                             math.prod(1+x for x in sorted(added)[:-3])-1,delta,robust,relative,ex3])
                print(*keys,result[0],result[1],len(added),
                      *(f"{v:+.3%}" for v in (result[4],isolated,delta,robust)),flush=True)
                if label!="full":
                    continue
                selected={d for d,k,_,_ in parts if k=="impulse"}
                for d,is_extra,*r in log:
                    kind=("impulse" if d in selected else "evening") if is_extra else "base"
                    trades.append([mode.label,rule,d,kind,*r])
                for other in ("skip","direct"):
                    if other not in history or other==rule:
                        continue
                    a,b=calendar(history[other]),calendar(parts)
                    dates=sorted(a.keys()|b.keys())
                    report=sensitivity({d:a.get(d,0.) for d in dates},{d:b.get(d,0.) for d in dates},idx)
                    changes.append([mode.label,rule,other,*report])
    save_csv(OUT/"summary.csv","market period rule active wins losses net cagr dd entries positive standalone "
             "standalone_ex3 vs_skip vs_skip_ex3 vs_direct vs_direct_ex3",rows)
    save_csv(OUT/"trades.csv","market rule day kind pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"sensitivity.csv","market rule reference delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",changes)


if __name__=="__main__":
    run()
