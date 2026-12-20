"""First five-minute relative or market drop of each UTC day, scored after costs."""
from pathlib import Path
import csv
import math
import numpy as np

from blind import reconcile
from daily_policy import SYMBOLS,EVENING_WEIGHT,TAKE
from daily_target import metrics,attribution
from exits import Exit,MARKETS,Order
from market import STEP,stamp,utc
from minute_spot import MINUTE,START,END,EXCLUDED
from regime_minute import month
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from risk_replay import replay
from rotation_data import panel,POOL
from spot_archive import DAY,months

OUT=Path("reports/daily/shock")
DEPTHS=(.0075,.015,.03)
MODES=("all","relative","absorb","buyers","broad")


def signals(raw):
    """Return minute at decision, not time at which the signal candle opened."""
    if raw.shape!=(4,1440,8) or not np.isfinite(raw).all():
        raise ValueError("Require one complete day for four assets")
    # Each decision uses 60 prior turnover minutes and one completed shock minute.
    i=np.arange(60,1364)
    close=raw[:,:,3]
    vol=raw[:,:,5]
    sums=np.pad(vol.cumsum(axis=1),((0,0),(1,0)))
    typical=(sums[:,i]-sums[:,i-60])/60
    change=close[:,i]/close[:,i-5]-1
    median=np.median(change,axis=0)
    active=(vol[:,i]>=2*typical)&(typical>0)
    green=(close[:,i]>close[:,i-1])&(close[:,i]>=(raw[:,i,1]+raw[:,i,2])/2)
    buying=raw[:,i,7]>vol[:,i]*.5
    selling=raw[:,i,7]<vol[:,i]*.5
    for level in DEPTHS:
        dip=active&(change<=-level)
        conditions={"all":dip,"relative":dip&(change-median<=-level*.75),
                    "absorb":dip&green&selling,"buyers":dip&green&buying,
                    "broad":dip&(median<=-level*.75)}
        for mode,mask in conditions.items():
            good=mask.any(axis=0)
            if good.any():
                k=int(good.argmax())
                j=int(np.argmin(np.where(mask[:,k],change[:,k],np.inf)))
                yield (mode,level),(int(i[k]+1),j)


def quarantined():
    # Apply the same exclusions to all rules and all assets, including 24h of lookback.
    with Path("reports/minute/differences.csv").open(encoding="utf-8") as file:
        days={stamp(r["time_utc"][:10]) for r in csv.DictReader(file)}
    days.update(EXCLUDED)
    return days|{day+DAY for day in days}


def build():
    data=panel()
    blocked=quarantined()
    print("Excluded days",sum(FIRST<=d<LAST for d in blocked),flush=True)
    plans={(m,d):[] for m in MODES for d in DEPTHS}
    for index,name in enumerate(months(START,END)):
        series=[month(a,name) for a in SYMBOLS]
        for offset in range(0,len(series[0]),1440):
            day=stamp(name+"-01")+offset*MINUTE
            if day in blocked:
                continue
            raw=np.stack([m[offset:offset+1440] for m in series])
            cache={}
            for key,(when,j) in signals(raw):
                quarter=when//15*15
                t=day+quarter*MINUTE
                k=(t-ORIGIN)//STEP
                a=POOL.index(SYMBOLS[j])
                if (quarter,j) not in cache:
                    prior=data[4,a,k-96:k]
                    if not np.isfinite(prior).all():
                        continue
                    cap=min(.01*np.quantile(prior,.25),.02*prior[-1]/15)
                    op,hi,lo,cl,base,quote,_,buy=raw[j,quarter:1426].T
                    vwap=np.divide(quote,base,out=op.copy(),where=base>0)
                    b=np.column_stack((op,hi,lo,cl,quote,vwap,base,buy))
                    reconcile(b,data[:6,a,k:k+(len(b)-1)//15])
                    o=Order(SYMBOLS[j]+"USDT",t,op[0],cap,EVENING_WEIGHT)
                    cache[quarter,j]=o,b
                plans[key].append((cache[quarter,j],when-quarter))
        if index%12==11:
            print("Checked through",name,flush=True)
    return plans


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    plans=build()
    rows,log=[],[]
    for (mode,level),plan in plans.items():
        book=[(o.time,[(o,b)]) for (o,b),wait in plan]
        for take in (0.,TAKE):
            override={o.time:Exit("shock",lead=30,entry_wait=wait,target=take) for (o,b),wait in plan}
            for market in MARKETS[:2]:
                stats,days,_,trades=replay(book,override,"stopped",market,FIRST,LAST)
                if not math.isclose(stats[2],metrics(days)[2],abs_tol=1e-10):
                    raise ValueError("Daily trade return mismatch")
                for period in ("full","early","recent"):
                    def included(date):
                        return period=="full" or (date>=utc(SPLIT)[:10])==(period=="recent")
                    daily={d:v for d,v in days.items() if included(d)}
                    pos,neg,net,win,loss,worst=metrics(daily)
                    tradeset=[r for r in trades if included(r[1][:10])]
                    ex3=math.prod(1+x for x in sorted(daily.values())[:-3])-1
                    rows.append([mode,level,take,market.label,period,len(daily),pos,neg,net,ex3,
                                 win,loss,worst,*attribution(tradeset,market),sum(r[8]>0 for r in tradeset)])
                log.extend([mode,level,take,market.label,o.pair,utc(o.time+wait*MINUTE),r[1],r[2],
                            r[5],r[7],r[9],days[r[1][:10]]] for ((o,b),wait),r in zip(plan,trades,strict=True))
                if market.label=="normal":
                    print(mode,level,take,stats[1],f"{stats[2]:+.2%}",flush=True)
    save_csv(OUT/"summary.csv","mode depth take market period signals wins losses net ex3 mean_win "
             "mean_loss worst filled bought gross fees slippage pnl break_even_per_side unfinished",rows)
    save_csv(OUT/"trades.csv","mode depth take market pair signal_utc entry_utc last_sale_utc paid "
             "reason pnl daily_net",log)


if __name__=="__main__":
    run()
