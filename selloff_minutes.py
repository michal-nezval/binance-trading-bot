"""Rebuild new and evening choices from minute archives, independent of quarter discrepancies."""
import math

import numpy as np

import rsi_2021 as old
from btc_lead import detect,rank
from btc_lead_account import combine
from daily_policy import SYMBOLS
from daily_switch import evaluate
from exits import MARKETS
from market import stamp,utc
from minute_spot import EXCLUDED
from premium_combined import paired
from regime_minute import month
from regime_test import FIRST,LAST
from report import save_csv
from rotation_data import panel
from rotation_run import load
from selloff_2021 import primary,evening_from_panel
from selloff_replay import select,OUT,RULES
from spot_archive import DAY,months
from strength_plan import generate


def rebuild(raw,prior):
    if raw.shape!=(4,1440,8) or prior.shape!=(4,96):
        raise ValueError("Invalid daily grid")
    if not np.isfinite(raw).all() or not np.isfinite(prior).all():
        raise ValueError("Unexpected missing minute")
    grid=np.full((5,4,192),np.nan)
    grid[0,:,96:]=raw[:,::15,0]
    grid[3,:,96:]=raw[:,14::15,3]
    grid[4,:,:96]=prior
    grid[4,:,96:]=raw[:,:,5].reshape(4,96,15).sum(axis=2)
    return grid


def prepare(bars):
    evening=[]
    orders={k:[] for k in RULES}
    old_days=set(EXCLUDED)
    previous=None
    days=[]
    for m in months("2021-02","2026-12"):
        btc=month("BTC",m)
        alts=[month(s,m) for s in SYMBOLS]
        for i in range(0,len(btc),1440):
            day=stamp(m+"-01")+i//1440*DAY
            if day in old_days:
                previous=None
                continue
            raw=np.stack([a[i:i+1440] for a in alts])
            if previous is None:
                previous=raw[:,:,5].reshape(4,96,15).sum(axis=2)
                continue
            data=rebuild(raw,previous)
            previous=data[4,:,96:].copy()
            today=btc[i:i+1440]
            e=evening_from_panel(data,day,raw,bars)
            if e is not None:
                evening.append(e)
            impulse=next((x for x in detect(today,fall=True) if x[:2]==("flow",.01)),None)
            asset=None
            if impulse is not None:
                d=impulse[2]
                j,move=rank(raw,d)[0]
                if move<impulse[3]:
                    asset=SYMBOLS[j]
                    for rule,o in select(day,d,asset,today,raw[j],data[4,j],bars).items():
                        orders[rule].append(o)
            days.append([utc(day)[:10],e.pair if e else None,asset])
        if m.endswith("-12"):
            print(m,len(days),"eligible days",flush=True)
    save_csv(OUT/"minute_dates.csv","day evening impulse",days)
    return evening,orders


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    before,trends=primary(np.load("data/flow_main.npy",mmap_mode="r")[:6,:,:365*96],bars)
    base={**before,**base}
    trend={**trends,**trend}
    evening,cases=prepare(bars)
    blocked={o.time//DAY for o in cases["direct"]}
    fallback=[o for o in evening if o.time//DAY not in blocked]
    rows,trades=[],[]
    for mode in MARKETS[:2]:
        for period,left,right in (("2021",old.BEGIN,FIRST),("full",FIRST,LAST)):
            history={}
            for name,extra in {"original":[],**cases}.items():
                plan=combine(base,evening if name=="original" else fallback,extra,mode.delay)
                parts=history[name]=[]
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,parts=parts)
                if stats[9] or stats[10]:
                    raise ValueError("Missing or incomplete trade")
                added=[v for _,k,v,n in parts if k=="impulse" and n]
                vs,ex3=paired(history["skip"],parts) if name in RULES else (None,None)
                rows.append([period,mode.label,name,*stats[:6],len(added),sum(x>0 for x in added),
                             math.prod(1+x for x in added)-1,vs,ex3])
                active={d for d,k,_,_ in parts if k=="impulse"}
                for d,is_extra,*r in log:
                    kind=("impulse" if d in active else "evening") if is_extra else "base"
                    trades.append([period,mode.label,name,d,kind,*r])
                print(mode.label,period,name,stats[0],stats[1],len(added),
                      f"{stats[3] if period=='2021' else stats[4]:+.3%}",flush=True)
    save_csv(OUT/"minutes.csv","period market rule active wins losses net cagr dd entries positive standalone vs_skip ex3",rows)
    save_csv(OUT/"minute_trades.csv","period market rule day kind pair entry_utc last_sale_utc paid reason residual pnl",trades)


if __name__=="__main__":
    run()
