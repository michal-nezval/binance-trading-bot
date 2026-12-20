"""Fit monthly early-exit decisions from settled hypothetical trades. Fully offline."""
import math
from dataclasses import dataclass,replace

import numpy as np

from evening_time import OUT as REF
from exits import MARKETS,fill
from market import stamp,utc
from prior_drop import cases
from regime_test import FIRST
from report import save_csv
from spot_archive import DAY

OUT=REF.parent/"exit-learning"
AGES=(60,120,180)
NAMES="return bounce pullback slope5 slope15 volatility flow5 flow15 turnover range".split()
RULES=("original","hour","mean","model","guard")


@dataclass(frozen=True)
class Observation:
    time:int
    pair:str
    age:int
    inputs:tuple
    benefit:float
    paid:float


def describe(bars,age,policy):
    """Minute age is for order submission. Only earlier candles may inform the score."""
    if age not in AGES or policy.name!="extra":
        raise ValueError("Unexpected evening decision")
    if policy.switch_signal is not None and policy.switch_signal<=age:
        return None
    b=np.asarray(bars[1:age],dtype=float)
    if b.shape!=(age-1,8) or not np.isfinite(b).all() or np.any(b[:,:4]<=0):
        raise ValueError("Incomplete price history")
    entry=b[0,5]
    close,volume,buy=b[:,3],b[:,4],b[:,7]
    if not entry>0 or np.any(volume<0) or np.any(buy<0) or np.any(buy>volume):
        raise ValueError("Invalid execution or turnover")
    if np.min(b[:,2])<=entry*(1-policy.stop) or np.max(close)>=entry*(1+policy.target):
        return None
    last=close[-1]
    def flow(n):
        total=volume[-n:].sum()
        return buy[-n:].sum()/total-.5 if total else 0.
    return (last/entry-1,last/b[:,2].min()-1,last/b[:,1].max()-1,
            last/close[-6]-1,last/close[-16]-1,np.std(np.diff(np.log(close))),
            flow(5),flow(15),math.log((1+volume[-15:].mean())/(1+volume[:-15].mean())),
            b[-15:,1].max()/b[-15:,2].min()-1)


def examples(plan,bars,market=MARKETS[0]):
    for group in plan:
        for t,batch,policy in group:
            if policy is None:
                continue
            o,=batch
            b=bars[o.pair,t]
            def value(rule):
                _,(qty,paid,price,sold,i,reason,left)=fill(b,125.,o.capacity,rule,market)
                if left:
                    raise ValueError("Unsettled training label")
                return paid,sold
            paid,base=value(policy)
            if not paid:
                continue
            for age in AGES:
                x=describe(b,age,policy)
                if x is None:
                    break
                # The order starts one minute after the feature cutoff, at 1 + age.
                spent,early=value(replace(policy,close_age=age))
                if spent!=paid:
                    raise ValueError("The purchase changed")
                yield Observation(t,o.pair,age,x,(early-base)/paid,paid)


def fit(history,month,age):
    """Fit separately by age using completed prior days only, at most two years."""
    cutoff=stamp(month+"-01")
    training=[r for r in history if r.age==age and cutoff-730*DAY<=r.time<cutoff]
    if len(training)<80:
        # Thin early months keep the original exit instead of borrowing later examples.
        return None
    x=np.array([r.inputs for r in training])
    y=np.array([r.benefit for r in training])
    if x.shape!=(len(y),len(NAMES)) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Missing training data")
    center=x.mean(0)
    scale=x.std(0).clip(1e-8)
    z=np.clip((x-center)/scale,-4.,4.)
    # Bound a single extreme event's influence. All reported P&L stays unclipped.
    y=y.clip(-.02,.02)
    mean=y.mean()
    w=np.linalg.solve(z.T@z+len(y)*np.eye(z.shape[1]),z.T@(y-mean))
    return len(y),max(r.time for r in training),mean,center,scale,w


def score(model,x):
    _,_,mean,center,scale,w=model
    return float(mean+np.clip((np.asarray(x)-center)/scale,-4.,4.)@w)


def signal(mode,age,mean,pred):
    if mode not in RULES or age not in AGES:
        raise ValueError("Unknown exit rule")
    if mean is None or pred is None:
        return mode=="hour" and age==60
    return {"original":False,"hour":age==60,"mean":mean>0,"model":pred>0,"guard":pred>.001}[mode]


def learn(history):
    plans={mode:{} for mode in RULES}
    models,log=[],[]
    cache={}
    for row in sorted(history,key=lambda r:(r.time,r.age)):
        if row.time<FIRST:
            continue
        month=utc(row.time)[:7]
        key=month,row.age
        if key not in cache:
            model=cache[key]=fit(history,month,row.age)
            if model is not None:
                count,through,mean,center,scale,w=model
                models.extend([*key,count,utc(through),mean,name,c,s,v]
                              for name,c,s,v in zip(NAMES,center,scale,w,strict=True))
        model=cache[key]
        mean=model[2] if model is not None else None
        pred=score(model,row.inputs) if model is not None else None
        flags=[]
        for mode,orders in plans.items():
            action=row.time not in orders and signal(mode,row.age,mean,pred)
            if action:
                orders[row.time]=row.age
            flags.append(int(action))
        log.append([utc(row.time)[:10],row.pair,row.age,utc(model[1]) if model else None,
                    mean,pred,row.benefit,row.paid,*flags])
    return plans,models,log


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    history,labels=[],[]
    for label,left,right,plan,trend,bars,_ in cases():
        if label=="recent":
            continue
        normal=list(examples(plan,bars))
        history.extend(normal)
        if label=="full":
            for market in MARKETS[:2]:
                values=normal if market==MARKETS[0] else examples(plan,bars,market)
                labels.extend([market.label,utc(r.time)[:10],r.pair,r.age,r.benefit,r.paid] for r in values)
        print(label,len(history),flush=True)
    decisions,models,log=learn(history)
    save_csv(OUT/"models.csv","month age count last_training_entry_utc mean feature center scale weight",models)
    save_csv(OUT/"scores.csv","day pair age last_training_entry_utc forecast_mean score benefit paid "+" ".join(RULES),log)
    save_csv(OUT/"labels.csv","market day pair age benefit paid",labels)
    save_csv(OUT/"choices.csv","rule time age",([key,t,age] for key,orders in decisions.items()
                                                 for t,age in sorted(orders.items())))
    for j,key in enumerate(RULES):
        rows=[r for r in log if r[8+j] and r[0]<"2026-12"]
        effect=sorted(r[6]*r[7] for r in rows)
        print(key,len(rows),sum(x>0 for x in effect),round(math.fsum(effect),2),
              round(math.fsum(effect[:-3]),2),round(math.fsum(r[6]*r[7] for r in rows if r[0]>="2025"),2))


if __name__=="__main__":
    run()
