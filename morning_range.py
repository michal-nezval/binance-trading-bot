"""First close above an Asian-session boundary. Completed spot candles only."""
import math

import numpy as np

from daily_fit import OUT as DAILY
from daily_policy import SYMBOLS,EVENING,EVENING_WEIGHT,TAKE
from daily_shock import quarantined
from exits import Exit,Order
from market import STEP,utc
from premium_combined import compare
from regime_test import FIRST,LAST,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import DAY

OUT=DAILY/"morning"
RANGE=32
LAST_CLOSE=EVENING//STEP
HISTORY=20
RULES=("break","break_flow","reclaim","reclaim_flow")


def signals(day,typical):
    """Return one decision per rule. Index i means that only bars [:i] are closed."""
    if day.shape!=(6,len(SYMBOLS),LAST_CLOSE) or typical.shape!=day.shape[1:]:
        raise ValueError("Expected complete morning and observation grid")
    _,high,low,close,volume,buy=day
    valid=np.isfinite(day).all(axis=(0,1))
    valid=np.logical_and.accumulate(valid)[RANGE:]
    valid&=(volume[:,:RANGE]>0).all()
    before=close[:,RANGE-1:-1]
    after=close[:,RANGE:]
    vol=volume[:,RANGE:]
    demand=(vol>=2*typical[:,RANGE:])&(typical[:,RANGE:]>0)&(buy[:,RANGE:]>.55*vol)
    for kind,bound in (("break",high[:,:RANGE].max(axis=1)),("reclaim",low[:,:RANGE].min(axis=1))):
        bound=bound[:,None]
        hit=(before<=bound)&(after>bound)&(vol>0)&valid
        if kind=="reclaim":
            hit&=before<bound
        distance=after/bound-1
        for suffix,mask in (("",hit),("_flow",hit&demand)):
            when=np.flatnonzero(mask.any(axis=0))
            if not len(when):
                continue
            i=int(when[0])
            j=int(np.argmax(np.where(mask[:,i],distance[:,i],-np.inf)))
            yield kind+suffix,RANGE+i+1,j,float(bound[j,0])


def plans(data,folder=OUT):
    a=data[:6,[POOL.index(s) for s in SYMBOLS]]
    days=a[4].reshape(len(SYMBOLS),-1,96)
    blocked=quarantined()
    orders={"original":[],**{rule:[] for rule in RULES}}
    log=[]
    for day in range(FIRST,LAST,DAY):
        if day in blocked:
            continue
        k=(day-ORIGIN)//STEP
        d=k//96
        # Median turnover at the same UTC quarter, fixed before the day begins.
        prior=days[:,d-HISTORY:d,:LAST_CLOSE]
        typical=np.median(prior,axis=1)
        for name,slot,j,level in signals(a[:,:,k:k+LAST_CLOSE],typical):
            i=k+slot
            history=a[4,j,i-96:i]
            if not np.isfinite(history).all():
                continue
            cap=min(.01*np.quantile(history,.25),.02*a[4,j,i]/15)
            if not math.isfinite(cap) or not math.isfinite(a[0,j,i+1]):
                raise ValueError("Missing waiting bar or entry")
            t=day+(slot+1)*STEP
            symbol=SYMBOLS[j]
            orders[name].append(Order(symbol+"USDT",t,float(a[0,j,i+1]),float(cap),EVENING_WEIGHT))
            median=typical[j,slot-1]
            log.append([name,utc(t-STEP),utc(t),symbol,level,a[3,j,i-2],a[3,j,i-1],a[4,j,i-1],
                        median if math.isfinite(median) else None,a[5,j,i-1]/a[4,j,i-1],cap])
    folder.mkdir(exist_ok=True,parents=True)
    save_csv(folder/"signals.csv","rule decision_utc entry_utc asset boundary previous_close close "
             "turnover prior_median buy_share capacity",log)
    return orders


if __name__=="__main__":
    data=panel()
    orders=plans(data)
    compare(data,orders,OUT,Exit("morning",lead=30,target=TAKE))
    (OUT/"close").mkdir(exist_ok=True)
    compare(data,orders,OUT/"close",Exit("morning",lead=30,hold=1440))
