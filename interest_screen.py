"""Causal spot replays using the number of open derivatives contracts as an observation."""
import argparse
import csv
import math
import numpy as np

from btc_lead import execution_bars,detect,rank
from daily_policy import SYMBOLS,EVENING,EVENING_WEIGHT
from exits import Exit,MARKETS,Order,fill
from interest_data import read,signals,OUT
from market import STEP,stamp,utc
from minute_spot import MINUTE
from regime_minute import month
from regime_test import ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import DAY

TIMINGS=("before","after5","after10")
RULES=("all","down","up","neutral")


def observation(points,d,timing):
    """Wait for publication. A before observation ends >=5 minutes before the signal."""
    if timing not in TIMINGS or not 65<=d<=EVENING//MINUTE:
        raise ValueError("Invalid signal or timing")
    if timing=="before":
        end=d//5*5-5
        when=d
    else:
        end=(d+4)//5*5
        when=end+(5 if timing=="after5" else 10)
    if when>EVENING//MINUTE:
        return None
    start=end-15
    if not all(0<points.get(i,0)<math.inf for i in range(start,end+1,5)):
        return None
    change=points[end]/points[start]-1
    category="down" if change<=-.01+1e-12 else "up" if change>=.01-1e-12 else "neutral"
    return when,start,end,change,category


def alternative(day,minute,asset,raw,vol):
    k=96+minute//15
    prev=vol[k-96:k]
    if len(prev)!=96 or not np.isfinite(prev).all():
        raise ValueError("Missing prior turnover")
    cap=min(.01*np.quantile(prev,.25),.02*prev[-1]/15)
    bars=execution_bars(raw,minute)
    order=Order(asset+"USDT",day+minute*MINUTE,float(bars[0,0]),float(cap),EVENING_WEIGHT)
    return order,bars


def cases(data,bars,level=.01):
    plans={(k,r):[] for k in TIMINGS for r in RULES}
    checks=[]
    with (OUT/f"archives-{level:g}.csv").open(encoding="utf-8") as file:
        archives={r["day"]:r for r in csv.DictReader(file)}
    for date,d,asset in signals(level):
        day=stamp(date)
        m=date[:7]
        offset=(day-stamp(m+"-01"))//MINUTE
        btc=month("BTC",m)[offset:offset+1440]
        raw=np.stack([month(a,m)[offset:offset+1440] for a in SYMBOLS])
        first=next(x for x in detect(btc,fall=True) if x[:2]==("flow",level))
        j,move=rank(raw,d)[0]
        if first[2]!=d or SYMBOLS[j]!=asset or move>=first[3]:
            raise ValueError("Changed spot selection")
        entry=archives[date]
        if entry["asset"]!=asset or int(entry["decision_minute"])!=d:
            raise ValueError("Changed archive selection")
        if entry["sha256"]=="missing":
            continue
        points,digest=read(asset,date)
        if digest!=entry["sha256"] or len(points)!=int(entry["samples"]):
            raise ValueError("Changed OI archive")
        k=(day-ORIGIN)//STEP
        v=data[4,POOL.index(asset),k-96:k+96]
        for timing in TIMINGS:
            result=observation(points,d,timing)
            if result is None:
                checks.append([date,d,asset,timing,None,None,None,None,"unavailable",None])
                continue
            when,start,end,change,category=result
            o,b=alternative(day,when,asset,raw[j],v)
            bars.setdefault((o.pair,o.time),b)
            for rule in ("all",category):
                plans[timing,rule].append(o)
            checks.append([date,d,asset,timing,start,end,when,change,category,o.capacity])
    save_csv(OUT/f"signals-{level:g}.csv","day spot_minute asset timing oi_from oi_to decision_minute change "
             "category limit",checks)
    return plans


def run(level=.01):
    bars={}
    plans=cases(panel(),bars,level)
    rows,trades=[],[]
    for (timing,rule),orders in plans.items():
        for market in MARKETS[:2]:
            pnl=[]
            for o in orders:
                policy=Exit("impulse",hold=210+market.delay)
                _,(_,paid,_,sold,_,reason,left)=fill(bars[o.pair,o.time],125.,o.capacity,policy,market)
                if left:
                    raise ValueError("Unsettled isolated trade")
                if paid:
                    pnl.append((utc(o.time),sold-paid))
                trades.append([timing,rule,market.label,utc(o.time),o.pair,paid,reason,sold-paid])
            values=sorted(x for _,x in pnl)
            recent=[x for d,x in pnl if d>="2025"]
            rows.append([timing,rule,market.label,len(orders),len(pnl),sum(v>0 for v in values),
                         math.fsum(values),math.fsum(values[:-3]),len(recent),math.fsum(recent)])
            print(timing,rule,market.label,len(pnl),sum(v>0 for v in values),
                  *(round(v,2) for v in rows[-1][6:]),flush=True)
    save_csv(OUT/f"screen-{level:g}.csv","timing rule market signals fills wins net_usdt ex3_usdt recent recent_usdt",rows)
    save_csv(OUT/f"trades-{level:g}.csv","timing rule market decision_utc pair paid reason net_usdt",trades)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--level",type=float,choices=(.005,.01),default=.01)
    run(p.parse_args().level)
