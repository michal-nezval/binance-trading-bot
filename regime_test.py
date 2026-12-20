"""Compare the fixed reversal signal with an adaptive intraday account."""
from pathlib import Path
import math

import numpy as np
from exits import BASKETS, Order, WARM, START, END, select
from engine import CAPITAL, Costs
from flow_screen import load_assets
from market import STEP, stamp, utc
from regime import classify
from report import save_csv
from spot_archive import DAY, HALTS

OUT=Path("reports/regime")
ORIGIN=stamp(WARM+"-01")
FIRST=stamp(START+"-01")
LAST=stamp(END+"-01")
SPLIT=stamp("2025-01-01")


def schedule(data,assets,btc,origin=ORIGIN,first=FIRST,last=LAST):
    result={}
    if first-origin<31*DAY or last-origin!=data.shape[-1]*STEP:
        raise ValueError("Invalid daily panel or warmup")
    for day in range(first,last,DAY):
        k=(day-origin)//STEP
        if day in HALTS:
            continue
        i,j,h=k-1,k-1-96*7,k-1-96*30
        # The previous day provides the entire volume history for the size cap.
        if not (np.isfinite(btc[[i,j,h]]).all() and np.isfinite(data[3,:,[i,j]]).all()
                and np.isfinite(data[4,:,k-96:k]).all()):
            continue
        pairs={a:(data[3,s,i],data[3,s,j]) for s,a in enumerate(assets)}
        result[day]=classify((btc[i],btc[j],btc[h]),pairs)
    return result


def entries(data,assets,btc,origin=ORIGIN,first=FIRST,last=LAST,*,wait=1):
    states=schedule(data,assets,btc,origin,first,last)
    reversal={}
    for o in select(data,assets,origin,first,wait=wait):
        reversal.setdefault(o.time//DAY*DAY,[]).append(o)
    momentum={}
    for day,state in states.items():
        if not state.leaders:
            continue
        k=(day-origin)//STEP
        momentum[day]=[]
        for asset in state.leaders:
            j=assets.index(asset)
            if not np.isfinite(data[4,j,k]):
                continue
            limit=min(.01*np.quantile(data[4,j,k-96:k],.25),.02*data[4,j,k]/15)
            if limit>=10:
                momentum[day].append(Order(asset+"USDT",day+STEP,float(data[0,j,k+1]),
                                           float(limit),.20))
    return states,reversal,momentum


def replay(a,assets,rev,mom,start,end,costs=Costs(),delay=0,*,origin=ORIGIN):
    cash=peak=CAPITAL
    dd=0.
    trades=[]
    days=[]
    for day in range(start,end,DAY):
        group=mom.get(day,rev.get(day,[]))
        curve=np.full(96,cash)
        for o in group:
            k=(day-origin)//STEP
            entry=(o.time-day)//STEP+delay
            if entry>=92:
                continue
            exit_bar=93 if day in mom else min(entry+14,93)
            j=assets.index(o.pair[:-4])
            op,_,low,close=a[:4,j,k:k+96]
            price=op[entry]
            if not np.isfinite(price) or (not delay and price!=o.open):
                raise ValueError("Mismatched price")
            qty=min(cash*o.weight/costs.buy,o.capacity)/price
            paid=qty*price*costs.buy
            if price*qty<10:
                continue
            stop=price*.92
            hits=np.flatnonzero(low[entry:exit_bar]<=stop)
            sell=op[exit_bar]
            if len(hits):
                exit_bar=entry+int(hits[0])
                sell=min(op[exit_bar],stop)
            net=qty*sell*costs.sell-paid
            curve[entry:exit_bar]+=qty*close[entry:exit_bar]*costs.sell-paid
            curve[exit_bar:]+=net
            trades.append([o.pair,utc(day+entry*STEP),utc(day+exit_bar*STEP),
                           "trend" if day in mom else "reversal",paid,net])
        if not np.isfinite(curve).all():
            raise ValueError("Bad intraday marks")
        high=np.maximum(peak,np.maximum.accumulate(curve))
        peak=float(high[-1])
        dd=max(dd,float(np.max(1-curve/high)))
        days.append(curve[-1]/cash-1)
        cash=float(curve[-1])
    if not math.isclose(CAPITAL+math.fsum(t[-1] for t in trades),cash,abs_tol=1e-6):
        raise ValueError("Cash mismatch")
    stats=[len(trades),np.count_nonzero(days),cash/CAPITAL-1,
           (cash/CAPITAL)**(365.2425/len(days))-1,dd,np.prod(1+np.sort(days)[:-3])-1]
    return stats,trades,days


def evaluate(name,data,btc):
    assets=BASKETS[name]
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    states,rev,mom=entries(data,assets,btc)
    save_csv(folder/"signals.csv","date btc_week btc_month leaders",(
        [utc(d)[:10],s.weekly,s.monthly," ".join(s.leaders)] for d,s in states.items()))
    save_csv(folder/"orders.csv","pair planned_utc open capacity weight",(
        [o.pair,utc(o.time),o.open,o.capacity,o.weight] for batch in mom.values() for o in batch))
    summary=[]
    for period,left,right in [("early",FIRST,SPLIT),("recent",SPLIT,LAST),("full",FIRST,LAST)]:
        for model,r,m in [("base",rev,{}),("leaders",{},mom),("switch",rev,mom)]:
            for case,costs,delay in [("normal",Costs(),0),("double",Costs(.002,.001),0),
                                     ("late",Costs(),1)]:
                stats,log,days=replay(data,assets,r,m,left,right,costs,delay)
                summary.append([period,model,case,*stats])
                if case=="normal":
                    print(name,period,model,*stats[:2],*(f"{x:.2%}" for x in stats[2:]),flush=True)
                    if period=="full":
                        save_csv(folder/(model+".csv"),"pair entry exit strategy paid net",log)
    save_csv(folder/"summary.csv","period strategy case trades days total cagr dd ex3",summary)


if __name__=="__main__":
    btc=None
    for name,assets in BASKETS.items():
        data=load_assets(assets,WARM,END)
        if name=="main":
            btc=data[3,0].copy()
        evaluate(name,data,btc)
