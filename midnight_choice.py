"""Rebuild account 20 from daily primary signals. Rank before the waiting quarter."""
import argparse
import csv
import math
from collections import defaultdict

import numpy as np

import rsi_2021 as old
from book_stress import engine,profile
from btc_lead_december import load_day
from daily_policy import SYMBOLS,EVENING_WEIGHT
from daily_shock import quarantined
from daily_switch import evaluate,schedule
from december_check import prices,BOUNDARY,WARM,END
from exits import MARKETS,Order
from market import STEP,stamp,utc
from midnight_extensions import minutes
from midnight_risk import OUT as REF
from minute_spot import MINUTE
from prior_size import sizing
from regime_minute import month
from regime_test import FIRST,SPLIT,LAST,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from rotation_run import load
from selloff_2021 import primary,exclusions
from spot_archive import ASSETS,DAY
from strength_plan import generate
from weekly_policy import allowed
from weekly_session import horizon,attribution
from weekly_windows import gaps

OUT=REF.parent/"choice"
RULES=("original","half","inverse","leader","adjusted","quiet","buyers","pullback","two","four")


def features(prior):
    """Only the 96 closed quarters before 00:00 UTC, ordered as SYMBOLS."""
    if (prior.shape!=(6,len(SYMBOLS),96) or not np.isfinite(prior).all()
            or np.min(prior[:4])<=0 or np.min(prior[4:])<0 or (prior[5]>prior[4]).any()):
        raise ValueError("Invalid completed day")
    close=prior[3]
    returns=np.diff(np.log(np.column_stack((prior[0,:,0],close))),axis=1)
    vol=np.sqrt((returns**2).sum(axis=1))
    move=close[:,-1]/close[:,-17]-1
    before=close[:,-17]/prior[0,:,0]-1
    quote=prior[4,:,-16:].sum(1)
    share=np.divide(prior[5,:,-16:].sum(1),quote,out=np.zeros_like(quote),where=quote>0)
    return move,before,vol,share,.01*np.quantile(prior[4],.25,axis=1)


def rank(inputs,key):
    move,before,vol,share,_=inputs
    if key not in RULES:
        raise ValueError("Unknown selector")
    score=move
    if key=="leader":
        score=-move
    elif key=="adjusted":
        score=move/np.maximum(vol,1e-8)
    elif key=="quiet":
        score=vol
    elif key=="buyers":
        score=-share
    elif key=="pullback":
        ok=(before>0)&(move<0)
        if ok.any():
            score=np.where(ok,move,np.inf)
    n={"two":2,"four":4}.get(key,1)
    indices=np.argsort(score,kind="stable")[:n]
    scale=1.
    if key=="half":
        scale=.5
    elif key=="inverse":
        scale=max(.2,min(1.,.02/max(1e-8,vol[indices[0]])))
    return [(int(j),float(scale/n)) for j in indices]


def orders(t,inputs,key,waiting_volume,entry_open):
    # The waiting bar can restrict the selected size. It cannot change the ranking.
    if t%DAY!=STEP:
        raise ValueError("Invalid midnight entry")
    for j,fraction in rank(inputs,key):
        cap=min(inputs[4][j],.02*waiting_volume[j]/15)
        if not (0<=waiting_volume[j]<math.inf and 0<entry_open[j]<math.inf):
            raise ValueError("Invalid order data")
        # daily_switch halves this weight exactly once including on stop cooldown days.
        yield Order(SYMBOLS[j]+"USDT",t,float(entry_open[j]),float(cap),EVENING_WEIGHT*fraction)


class History(dict):
    """Load minute data only at attempted entries, retaining the primary windows."""
    def __init__(self,bars,subset,origin,data,online):
        super().__init__(bars)
        self.subset,self.origin,self.data,self.online=subset,origin,data,online

    def __missing__(self,key):
        pair,t=key
        day=t-STEP
        if day%DAY or pair[:-4] not in SYMBOLS:
            raise KeyError(key)
        asset=pair[:-4]
        k=(day-self.origin)//STEP
        if day>=BOUNDARY:
            raw=load_day(asset,day,self.data,self.online)
        else:
            m=utc(day)[:7]
            i=(day-stamp(m+"-01"))//MINUTE
            raw=month(asset,m)[i:i+1440]
        bars=minutes(raw,self.subset[:,SYMBOLS.index(asset),k:k+96])
        self[key]=bars
        return bars


def cases(online):
    for name in ("full","2021","december"):
        if name=="full":
            data,names,origin,left,right=panel(),POOL,ORIGIN,FIRST,LAST
            base,trend=generate(data)["main","both"]
            original=load({"base":(base,trend)},data,False)
            blocked=quarantined()
        elif name=="2021":
            data=np.load("data/flow_main.npy",mmap_mode="r")[:6,:,:365*96]
            names,origin,left,right=ASSETS,old.ORIGIN,old.BEGIN,FIRST
            original={}
            base,trend=primary(data,original)
            blocked=exclusions()
        else:
            data,names,origin,left,right=prices(False),ASSETS,WARM,BOUNDARY,END
            original,base,trend,blocked={},{},{},set()
        subset=data[:6,[names.index(a) for a in SYMBOLS]]
        bars=History(original,subset,origin,data,online)
        signals={}
        seed=[]
        for day in range(left,right,DAY):
            if day in blocked:
                continue
            k=(day-origin)//STEP
            t=day+STEP
            inputs=features(subset[:,:,k-96:k])
            signals[t]=(inputs,subset[4,:,k],subset[0,:,k+1])
            seed.extend(orders(t,inputs,"original",*signals[t][1:]))
        plan=horizon(list(schedule(base,seed,True)),True)
        yield name,left,right,plan,trend,bars,signals
        if name=="full":
            yield "recent",SPLIT,right,plan,trend,bars,signals


def choose(plan,signals,key):
    def batch(t):
        inputs,waiting,op=signals[t]
        return list(orders(t,inputs,key,waiting,op))
    return [[(t,batch(t) if p else b,p) for t,b,p in group] for group in plan]


def summarize(stats,log,left,right):
    if stats[9] or stats[10] or any(r[5]>0 and r[4][:10]!=r[0] for r in log):
        raise ValueError("Unsettled transaction")
    weeks=list(attribution(log,left,right))
    extra=[r for r in log if r[1] and r[5]>0]
    daily=defaultdict(list)
    for r in extra:
        daily[r[0]].append(r)
    pnl=math.fsum(r[-1] for r in extra)
    paid=math.fsum(r[5] for r in extra)
    if not paid:
        raise ValueError("No supplemental purchases")
    day_pnl=[math.fsum(r[-1] for r in group) for group in daily.values()]
    return [stats[3],stats[4] if left in (FIRST,SPLIT) else "",stats[5],stats[6],
            len(weeks),sum(w[6]>0 for w in weeks),sum(w[1]=="idle" for w in weeks),
            len(extra),len(daily),sum(x>0 for x in day_pnl),paid,pnl,100*pnl/paid,
            min(day_pnl),sum(r[2]>168 for r in gaps(log))]


def run(online=False):
    OUT.mkdir(exist_ok=True,parents=True)
    with (REF/"targets.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    params=profile()
    rows,trades=[],[]
    for label,left,right,plan,trend,bars,signals in cases(online):
        for mode in MARKETS[:2]:
            executor=None
            if label in ("full","recent"):
                executor=engine("stress" if mode.label=="thin" else "original",params,{},trend,[])
            for key in RULES:
                groups=choose(plan,signals,key)
                stats,log=evaluate(groups,trend,bars,mode,left,right=right,
                                   size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                                   base_executor=executor,extra_executor=executor)
                result=summarize(stats,log,left,right)
                if key=="original":
                    ref=refs[label,mode.label]
                    for i,k in ((0,"net"),(2,"dd"),(3,"extra_net"),(5,"wins"),(7,"entries"),(11,"pnl")):
                        if not math.isclose(result[i],float(ref[k]),abs_tol=1e-8):
                            raise ValueError("Different account 20 "+k)
                prefix=[label,mode.label,key]
                rows.append([*prefix,*result])
                trades.extend([*prefix,*r] for r in log)
                print(*prefix,result[5],f"{result[3]:+.3%}",*(round(x,3) for x in result[11:14]),flush=True)
    save_csv(OUT/"summary.csv","period market rule net cagr dd extra_net weeks wins idle entries days "
             "winning_days paid pnl per100 worst_usdt gaps",rows)
    save_csv(OUT/"trades.csv","period market rule day extra pair entry sale paid reason unsold pnl",trades)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
