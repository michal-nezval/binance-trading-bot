"""Replay the frozen selloff rules in February–December 2021 and December 2026."""
import csv
import math

import numpy as np

import early
import rsi_2021 as old
from btc_lead import detect,rank
from btc_lead_account import combine
from btc_lead_december import load_day,FOLDER
from btc_strength import strength
from daily_frequency import pick
from daily_policy import SYMBOLS,EVENING_WEIGHT
from daily_switch import evaluate
from december_check import prices,book,BOUNDARY,WARM,END
from exits import MARKETS,Order
from market import STEP,stamp,utc
from micro_integrity import compare
from minute_spot import EXCLUDED,MINUTE
from premium_combined import paired
from regime_minute import month
from regime_test import FIRST,entries
from report import save_csv
from selloff_replay import select,OUT,RULES
from spot_archive import ASSETS,DAY,months
from strength_plan import OUT as STRENGTH,assemble,leaders,sized,btc_closes


def primary(a,bars):
    flags,growth={},{}
    _,rev,mom=entries(a,ASSETS,a[3,0],old.ORIGIN,old.BEGIN,FIRST)
    btc=btc_closes(a[3,0],old.ORIGIN)
    for day in mom:
        k=(day-old.ORIGIN)//STEP
        flags[day]=strength(btc[k-1-30*96:k:96])
        orders=leaders(a,ASSETS,day,old.ORIGIN,ASSETS)
        if orders:
            growth[day]=orders
    rev={d:sized(a,batch,False,old.ORIGIN,ASSETS) for d,batch in rev.items()}
    base,trend=assemble(flags,rev,growth,"both")
    for t,batch in base.items():
        for o in batch:
            raw=early.archive((o.pair,t//DAY*DAY,False),**old.SOURCE)
            series,missing=early.minutes(o,raw)
            if missing:
                raise ValueError("Missing primary minutes")
            bars[o.pair,t]=series
    return base,trend


def exclusions():
    differences=[]
    counts=[]
    for asset in ("BTC",)+SYMBOLS:
        for m in months("2021-02","2022-01"):
            n,rows=compare(asset,m)
            differences.extend(rows)
            counts.append([asset,m,n,len(rows)])
    save_csv(OUT/"2021_months.csv","asset month quarters differences",counts)
    save_csv(OUT/"2021_differences.csv","asset time_utc field minute_sum quarter relative_difference",differences)
    bad=set(EXCLUDED)|{stamp(r[1][:10]) for r in differences}
    bad.update([d+DAY for d in bad])
    print(sum(n for _,_,n,_ in counts),"quarters",len(differences),"differences",
          sum(old.BEGIN<=d<FIRST for d in bad),"excluded dates",flush=True)
    return bad


def evening_order(a,day,raw,bars):
    offset=(day-old.ORIGIN)//STEP
    data=a[:,[ASSETS.index(s) for s in SYMBOLS],offset-96:offset+96]
    return evening_from_panel(data,day,raw,bars)


def evening_from_panel(data,day,raw,bars):
    k,j=pick(data,96,"laggard")
    cap=min(.01*np.quantile(data[4,j,k-96:k],.25),.02*data[4,j,k]/15)
    if not math.isfinite(cap) or cap<10:
        return None
    t=day+(k+1-96)*STEP
    o=Order(SYMBOLS[j]+"USDT",t,float(data[0,j,k+1]),float(cap),EVENING_WEIGHT)
    op,hi,lo,cl,base,quote,_,buy=raw[j,(t-day)//MINUTE:1426].T
    vwap=np.divide(quote,base,out=op.copy(),where=base>0)
    if len(op)!=241 or not math.isclose(op[0],o.open,rel_tol=1e-8):
        raise ValueError("Invalid evening window")
    bars.setdefault((o.pair,t),np.column_stack((op,hi,lo,cl,quote,vwap,base,buy)))
    return o


def prepare(past):
    bars={}
    choices={k:[] for k in RULES}
    evening=[]
    if past:
        data=np.load("data/flow_main.npy",mmap_mode="r")[:6,:,:365*96]
        base,trend=primary(data,bars)
        left,right,origin=old.BEGIN,FIRST,old.ORIGIN
        blocked=exclusions()
    else:
        data=prices(False)
        left,right,origin=BOUNDARY,END,WARM
        blocked=set()
        base,trend={},{}
        for t,((o,series),) in book(data,False):
            bars[o.pair,t]=series
            evening.append(o)
    for day in range(left,right,DAY):
        if day in blocked:
            continue
        if past:
            m=utc(day)[:7]
            i=(day-stamp(m+"-01"))//MINUTE
            btc=month("BTC",m)[i:i+1440]
            raw=np.stack([month(a,m)[i:i+1440] for a in SYMBOLS])
            order=evening_order(data,day,raw,bars)
            if order:
                evening.append(order)
        else:
            btc=load_day("BTC",day,data,False)
        signal=next((x for x in detect(btc,fall=True) if x[:2]==("flow",.01)),None)
        if signal is None:
            continue
        if not past:
            raw=np.stack([load_day(s,day,data,False) for s in SYMBOLS])
        d=signal[2]
        j,move=rank(raw,d)[0]
        if move>=signal[3]:
            continue
        k=(day-origin)//STEP
        volume=data[4,ASSETS.index(SYMBOLS[j]),k-96:k+96]
        for name,o in select(day,d,SYMBOLS[j],btc,raw[j],volume,bars).items():
            choices[name].append(o)
    return base,trend,bars,evening,choices,left,right


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    rows,trades=[],[]
    for past,label in ((True,"2021"),(False,"december")):
        base,trend,bars,evening,cases,left,right=prepare(past)
        skip={o.time//DAY for o in cases["direct"]}
        remainder=[o for o in evening if o.time//DAY not in skip]
        with (STRENGTH/"checks.csv" if past else FOLDER/"summary.csv").open(encoding="utf-8") as file:
            refs={(r["market"],r["rule"]):float(r["net"]) for r in csv.DictReader(file)
                  if not past or r["basket"]=="2021"}
        for market in MARKETS[:2]:
            history={}
            for name,extra in {"primary":[],"original":[],**cases}.items():
                fallback=[] if name=="primary" else evening if name=="original" else remainder
                plan=combine(base,fallback,extra,market.delay)
                parts=history[name]=[]
                stats,log=evaluate(plan,trend,bars,market,left,right=right,parts=parts)
                check=({"primary":"both"} if past else {"original":"original","direct":"oversold"}).get(name)
                if check and not math.isclose(stats[3],refs[market.label,check],abs_tol=1e-9):
                    raise ValueError("Reference mismatch "+label+" "+name)
                if stats[9] or stats[10]:
                    raise ValueError("Missing or incomplete trade")
                added=[v for _,kind,v,n in parts if kind=="impulse" and n]
                vs,ex3=paired(history["skip"],parts) if name in RULES else (None,None)
                rows.append([label,market.label,name,*stats[:4],stats[5],len(added),sum(v>0 for v in added),
                             math.prod(1+x for x in added)-1,vs,ex3])
                active={d for d,kind,v,n in parts if kind=="impulse"}
                for d,is_extra,*r in log:
                    kind=("impulse" if d in active else "evening") if is_extra else "base"
                    trades.append([label,market.label,name,d,kind,*r])
                print(label,market.label,name,*stats[:2],len(added),f"{stats[3]:+.3%}",flush=True)
    save_csv(OUT/"extensions.csv","period market rule active wins losses net dd entries positive standalone vs_skip ex3",rows)
    save_csv(OUT/"extension_trades.csv","period market rule day kind pair entry_utc last_sale_utc paid reason residual pnl",trades)


if __name__=="__main__":
    run()
