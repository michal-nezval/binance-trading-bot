"""Sequential choice of entry time using only closed candles and prior-month outcomes."""
import csv
import math
import numpy as np

from daily_policy import SYMBOLS,SLOTS
from daily_shock import quarantined
from entry_clock import OUT as REF
from entry_clock_audit import TIMES
from market import STEP,stamp,utc
from regime_test import FIRST,LAST,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import DAY

OUT=REF/"learn"
START=stamp("2023-01-01")
RULES=("evening","random","average","adaptive","guard")
INPUTS="hour four_hours market_hour market_four dispersion pressure volume volatility location".split()
SEED=61219


def describe(data,k):
    """Five instruments ordered BTC, ETH, SOL, XRP, DOGE. No values at k or later."""
    if k<96 or k>data.shape[-1]:
        raise ValueError("Invalid signal time")
    block=data[:6,:,k-96:k]
    if block.shape!=(6,5,96) or not np.isfinite(block).all():
        raise ValueError("Incomplete decision history")
    _,high,low,close,volume,buy=block
    if np.any(close<=0) or np.any(volume<0) or np.any(buy<0) or np.any(buy>volume):
        raise ValueError("Invalid order flow")
    four=close[:,-1]/close[:,-17]-1
    j=1+int(np.argmin(four[1:]))
    hour=close[:,-1]/close[:,-5]-1
    lo,hi=low[j,-16:].min(),high[j,-16:].max()
    activity=volume[j,-4:].sum()
    pressure=buy[j,-4:].sum()/activity-.5 if activity else 0.
    turnover=math.log((1+activity/4)/(1+volume[j,-96:-4].mean()))
    volatility=np.std(np.diff(np.log(close[j])))
    location=(close[j,-1]-lo)/max(hi-lo,close[j,-1]*1e-8)-.5
    return SYMBOLS[j-1]+"USDT",(hour[j],four[j],hour[0],four[0],four[1:].mean()-four[j],
                                pressure,turnover,volatility,location)


def inputs():
    a=panel()[:6,[POOL.index(s) for s in ("BTC",*SYMBOLS)]]
    blocked=quarantined()
    for day in range(FIRST,LAST,DAY):
        if day in blocked:
            continue
        yield day,[describe(a,(day-ORIGIN)//STEP+s) for s in SLOTS]


def results():
    lookup={}
    with (REF/"matched.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            key=r["market"],stamp(r["day"]),TIMES.index(r["scheduled_utc"])
            if key in lookup or not math.isclose(float(r["sold"])-float(r["paid"]),float(r["net"]),abs_tol=1e-7):
                raise ValueError("Unexpected fixed-size execution")
            lookup[key]=(r["pair"],float(r["paid"]),float(r["net"]))
    return lookup


def policy_fit(x,y,kind):
    """Estimate buy-now advantage versus continuing by the later fitted rules."""
    if kind not in ("average","adaptive","guard") or x.shape!=(len(y),6,len(INPUTS)) or y.shape!=(len(x),6):
        raise ValueError("Unexpected training matrix")
    if not np.isfinite(x).all() or not np.isfinite(y).all() or len(y)<150:
        raise ValueError("Insufficient prior observations")
    margin=.001 if kind=="guard" else 0.
    future=y[:,-1].copy()
    models={}
    for j in reversed(range(5)):
        current=x[:,j]
        center=current.mean(0)
        scale=current.std(0).clip(1e-8)
        z=np.clip((current-center)/scale,-4.,4.)
        benefit=(y[:,j]-future).clip(-.02,.02)
        mean=benefit.mean()
        w=np.zeros(len(INPUTS))
        if kind!="average":
            w=np.linalg.solve(z.T@z+len(y)*np.eye(len(INPUTS)),z.T@(benefit-mean))
        models[j]=mean,center,scale,w,margin
        future=np.where(mean+z@w>margin,y[:,j],future)
    return models


def monthly(days,x,y,cutoff,kind):
    if cutoff%DAY or utc(cutoff)[8:10]!="01":
        raise ValueError("Expected first day of forecast month")
    eligible=(days>=cutoff-730*DAY)&(days<cutoff)
    fit=policy_fit(x[eligible],y[eligible],kind)
    return fit,days[eligible].max(),int(eligible.sum())


def choose(model,features):
    """Stop at the very first positive advantage. Never compare with later scores."""
    seen=[]
    for j in range(5):
        mean,center,scale,w,margin=model[j]
        score=float(mean+np.clip((features[j]-center)/scale,-4.,4.)@w)
        if not math.isfinite(score):
            raise ValueError("Invalid forecast")
        seen.append(score)
        if score>margin:
            return j,seen
    return 5,seen


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    outcomes=results()
    observations=list(inputs())
    days=np.array([day for day,_ in observations])
    x=np.array([[v for pair,v in row] for day,row in observations])
    y=np.zeros((len(days),6))
    for i,(day,values) in enumerate(observations):
        for j,(asset,_) in enumerate(values):
            # Missing optional orders (e.g. priority trade) have zero incremental cash flow.
            pair,paid,net=outcomes.get(("normal",day,j),(asset,0.,0.))
            if pair!=asset:
                raise ValueError("Changed laggard")
            y[i,j]=net/125.
    rng=np.random.default_rng(SEED)
    models,choices,scores=[],[],[]
    cache={}
    for i,(day,values) in enumerate(observations):
        if day<START:
            continue
        date=utc(day)[:10]
        cutoff=stamp(date[:7]+"-01")
        for key in RULES:
            if key=="evening":
                j=5
            elif key=="random":
                j=int(rng.integers(6))
            else:
                if (cutoff,key) not in cache:
                    model,last,count=monthly(days,x,y,cutoff,key)
                    cache[cutoff,key]=model
                    for slot,(offset,center,scale,w,margin) in model.items():
                        models.extend([date[:7],key,slot,utc(last)[:10],count,offset,margin,f,c,s,v]
                                      for f,c,s,v in zip(INPUTS,center,scale,w,strict=True))
                j,seen=choose(cache[cutoff,key],x[i])
                scores.extend([date,key,utc(day+SLOTS[k]*STEP),values[k][0],value,int(j==k)]
                              for k,value in enumerate(seen))
            choices.append([date,key,utc(day+SLOTS[j]*STEP),TIMES[j],values[j][0]])
    save_csv(OUT/"models.csv","month rule slot last_training_day days intercept margin feature center scale weight",models)
    save_csv(OUT/"scores.csv","day rule decision_utc pair advantage selected",scores)
    save_csv(OUT/"choices.csv","day rule decision_utc scheduled_utc pair",choices)
    for m in ("normal","thin"):
        for key in RULES:
            rows=[outcomes.get((m,stamp(d),TIMES.index(t)),("",0.,0.)) for d,r,_,t,_ in choices if key==r]
            print(m,key,len(rows),sum(p>0 for _,p,v in rows),sum(v>0 for _,p,v in rows),
                  round(math.fsum(v for _,p,v in rows),2))


if __name__=="__main__":
    run()
