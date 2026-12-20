"""Rebuild midnight candidates outside the January 2022 – November 2026 session study."""
import argparse
import math
import numpy as np

import rsi_2021 as old
from blind import reconcile
from btc_lead_december import load_day
from daily_frequency import pick
from daily_policy import SYMBOLS,EVENING_WEIGHT
from daily_switch import evaluate,schedule
from december_check import prices,BOUNDARY,WARM,END
from exits import MARKETS,Order
from market import STEP,stamp,utc
from midnight_risk import RULES,OUT,variant
from minute_spot import MINUTE
from prior_size import sizing
from regime_minute import month
from regime_test import FIRST
from report import save_csv
from selloff_2021 import primary,exclusions
from spot_archive import ASSETS,DAY
from weekly_policy import allowed
from weekly_session import attribution,horizon


def candidate(subset,k,day):
    if k<96 or k+96>subset.shape[-1]:
        raise ValueError("Incomplete day or lookback")
    _,j=pick(subset,k,"laggard",0)
    cap=min(.01*np.quantile(subset[4,j,k-96:k],.25),.02*subset[4,j,k]/15)
    if not math.isfinite(cap):
        raise ValueError("Non-finite turnover limit")
    if cap>=10:
        return Order(SYMBOLS[j]+"USDT",day+STEP,float(subset[0,j,k+1]),float(cap),EVENING_WEIGHT)


def minutes(raw,quarters):
    if raw.shape!=(1440,8) or not np.isfinite(raw).all():
        raise ValueError("Invalid minute archive")
    op,hi,lo,cl,base,quote,_,buy=raw[15:1426].T
    vwap=np.divide(quote,base,out=op.copy(),where=base>0)
    bars=np.column_stack((op,hi,lo,cl,quote,vwap,base,buy))
    reconcile(bars,quarters[:,1:95])
    return bars


def sample(past,online=False):
    bars={}
    if past:
        data=np.load("data/flow_main.npy",mmap_mode="r")[:6,:,:365*96]
        base,trend=primary(data,bars)
        left,right,origin=old.BEGIN,FIRST,old.ORIGIN
        blocked=exclusions()
    else:
        data=prices(False)
        left,right,origin=BOUNDARY,END,WARM
        base,trend,blocked={},{},set()
    subset=data[:6,[ASSETS.index(a) for a in SYMBOLS]]
    orders=[]
    for day in range(left,right,DAY):
        if day in blocked:
            continue
        k=(day-origin)//STEP
        o=candidate(subset,k,day)
        if not o:
            continue
        orders.append(o)
        if o.time in base:
            continue
        asset=o.pair[:-4]
        if past:
            m=utc(day)[:7]
            i=(day-stamp(m+"-01"))//MINUTE
            raw=month(asset,m)[i:i+1440]
        else:
            raw=load_day(asset,day,data,online)
        bars[o.pair,o.time]=minutes(raw,subset[:,SYMBOLS.index(asset),k:k+96])
    plan=horizon(list(schedule(base,orders,True)),True)
    return plan,trend,bars,left,right


def run(online):
    OUT.mkdir(exist_ok=True,parents=True)
    results,trades=[],[]
    for label,past in (("december",False),("2021",True)):
        plan,trend,bars,left,right=sample(past,online)
        for mode in MARKETS[:2]:
            for key in RULES:
                prefix=[label,mode.label,key]
                stats,log=evaluate(variant(plan,key),trend,bars,mode,left,right=right,
                                   size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"))
                if stats[9] or stats[10]:
                    raise ValueError("Unsettled order")
                extra=[r for r in log if r[1] and r[5]>0]
                weeks=list(attribution(log,left,right))
                results.append([*prefix,utc(left)[:10],utc(right)[:10],*stats[3:4],stats[5],stats[6],
                                len(weeks),sum(w[6]>0 for w in weeks),len(extra),sum(r[-1]>0 for r in extra)])
                trades.extend([*prefix,*r] for r in log)
                print(*prefix,*(f"{v:+.3%}" for v in results[-1][5:8]),*results[-1][8:],flush=True)
    save_csv(OUT/"extensions.csv","period market rule start end_exclusive net dd extra_net weeks wins entries profitable",results)
    save_csv(OUT/"extension_trades.csv","period market rule day extra pair entry sale paid reason unsold pnl",trades)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
