"""Causal first-daily premium signals. All simulated positions use spot prices exclusively."""
import math
import numpy as np

from daily_policy import SYMBOLS,EVENING_WEIGHT
from daily_shock import quarantined
from engine import Costs
from exits import Order
from flow_screen import trailing
from market import STEP,utc
from premium_data import panel as premium_panel,OUT
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import DAY

RULES=("discount","premium","recovery")
LEVELS=(5,10,20)
IDS=[POOL.index(s) for s in SYMBOLS]


def spread(closes):
    """Four complete 15m index closes relative to BTC, in basis points."""
    if closes.ndim!=2 or closes.shape[0]!=5:
        raise ValueError("BTC plus four alternative markets required")
    return trailing((closes[1:]-closes[:1])*10000.,4)/4


def first(values,rule,level):
    """Column 0 is the completed 23:30 candle, 1 is 23:45. Tie order is fixed."""
    if values.shape!=(4,92) or rule not in RULES or level<=0:
        raise ValueError("Unexpected daily premium window")
    before,now=values[:,:-1],values[:,1:]
    valid=np.isfinite(now).all(0)
    if rule=="discount":
        score=-now
    elif rule=="premium":
        score=now
    else:
        valid&=np.isfinite(before).all(0)
        score=np.where(now>-level,-before,-np.inf)
    hits=np.flatnonzero(valid&(score>=level).any(0))
    if not len(hits):
        return None
    i=int(hits[0])
    return i,int(score[:,i].argmax())


def normalize(history,observations):
    """Fixed per-day scale from 30 days ending before the first compared observation."""
    if history.shape!=(4,30*96) or observations.shape!=(4,92):
        raise ValueError("Invalid premium normalization window")
    if np.min(np.isfinite(history).sum(axis=1))<27*96:
        return None
    low,median,high=np.nanquantile(history,[.25,.5,.75],axis=1)
    scale=(high-low)/1.349
    if np.any(scale<=0):
        return None
    return (observations-median[:,None])/scale[:,None]


def plans(data,premiums,*,scaled=False):
    if premiums.shape!=(4,5,data.shape[-1]):
        raise ValueError("Unaligned premium series")
    values=spread(premiums[3])
    cases={(rule,n):[] for rule in RULES for n in ((2,3,5) if scaled else LEVELS)}
    skip=quarantined()
    ledger=[]
    for day in range(FIRST,LAST,DAY):
        if day in skip:
            continue
        k=(day-ORIGIN)//STEP
        window=values[:,k-2:k+90]
        if scaled:
            window=normalize(values[:,k-2-30*96:k-2],window)
            if window is None:
                continue
        for (rule,n),orders in cases.items():
            pick=first(window,rule,n)
            if pick is None:
                continue
            slot,j=pick
            i=k+slot
            p=IDS[j]
            depth=data[4,p,i-96:i]
            if not np.isfinite(depth).all():
                continue
            cap=min(.01*np.quantile(depth,.25),.02*data[4,p,i]/15)
            if not math.isfinite(cap):
                raise ValueError("Invalid spot capacity")
            t=day+(slot+1)*STEP
            orders.append(Order(SYMBOLS[j]+"USDT",t,float(data[0,p,i+1]),float(cap),EVENING_WEIGHT))
            ledger.append([rule,n,utc(t-STEP),utc(t),SYMBOLS[j],values[j,i-2],values[j,i-1],cap,
                           window[j,slot],window[j,slot+1]])
    folder=OUT/"scaled" if scaled else OUT
    folder.mkdir(exist_ok=True,parents=True)
    unit="threshold_scale" if scaled else "threshold_bp"
    save_csv(folder/"signals.csv","rule "+unit+" decision_utc entry_utc asset prior_bp observed_bp "
             "capacity prior_score score",ledger)
    return cases


def screen(data,cases):
    costs=Costs()
    rows=[]
    for (rule,n),orders in cases.items():
        returns=[]
        for o in orders:
            if o.capacity<10:
                continue
            j=POOL.index(o.pair[:-4])
            k=(o.time-ORIGIN)//STEP
            end=min(k+14,k//96*96+93)
            stops=np.flatnonzero(data[2,j,k:end]<=o.open*.92)
            sale=min(.92*o.open,data[0,j,k+int(stops[0])]) if len(stops) else data[0,j,end]
            returns.append((o.time,sale*costs.sell/(o.open*costs.buy)-1))
        for label,start,stop in (("early",FIRST,SPLIT),("recent",SPLIT,LAST),("full",FIRST,LAST)):
            gains=[r for t,r in returns if start<=t<stop]
            if not gains:
                continue
            average=math.fsum(gains)/len(gains)
            rows.append([rule,n,label,len(gains),sum(r>0 for r in gains),average,
                         math.prod(1+EVENING_WEIGHT*r for r in gains)-1])
            print(rule,n,label,len(gains),f"{average:+.3%}",flush=True)
    save_csv(OUT/"screen.csv","rule threshold_bp period signals wins mean_net indicative_account",rows)


if __name__=="__main__":
    a=panel()
    screen(a,plans(a,premium_panel()))
