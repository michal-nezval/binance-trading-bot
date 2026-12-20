"""Monthly cross-sectional evening forecasts from previously settled paper outcomes."""
import csv
import math
from pathlib import Path

import numpy as np

from daily_frequency import window
from daily_policy import EVENING,EVENING_WEIGHT,SYMBOLS,TAKE
from daily_switch import evaluate,schedule
from exits import Exit,MARKETS,Order,fill
from market import STEP,stamp,utc
from minute_spot import EXCLUDED
from premium_combined import paired
from prior_size import sizing
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from rotation_run import load
from selloff_replay import OUT as REF
from spot_archive import DAY,ASSETS
from strength_plan import generate

OUT=Path("reports/daily/evening-rank")
FEATURES="quarter hour four day vol range flow volume pressure distance shock".split()
RULES=("laggard","net","win","stable")
TRAIN=stamp("2021-02-01")
POLICY=Exit("extra",lead=30,target=TAKE)


def describe(data):
    """Four assets, only the 97 completed quarters strictly before the decision."""
    if data.shape!=(6,4,97) or not np.isfinite(data).all():
        raise ValueError("Incomplete history")
    _,high,low,close,volume,buy=data
    if np.any((low<=0)|(high<low)|(close<=0)|(volume<0)|(buy<0)|(buy>volume+1e-6)):
        raise ValueError("Invalid history")
    r=np.diff(np.log(close),axis=1)
    vol=np.sqrt(np.mean(r*r,axis=1)).clip(.0001)
    def move(n):
        return r[:,-n:].sum(1)/vol/math.sqrt(n)
    lo,hi=low[:,-16:].min(1),high[:,-16:].max(1)
    location=(close[:,-1]-lo)/np.maximum(hi-lo,lo*1e-8)-.5
    def flow(n):
        return (buy[:,-n:].sum(1)-.5*volume[:,-n:].sum(1))/volume[:,-n:].sum(1).clip(1)
    ratio=np.log((1+volume[:,-4:].mean(1))/(1+volume[:,-96:-4].mean(1)))
    raw=close[:,-1]/close[:,-17]-1
    x=np.column_stack((move(1),move(4),move(16),move(96),np.log(vol),location,flow(4),
                       ratio,flow(16),raw,move(4)*ratio))
    return x-x.mean(0),int(np.argmin(raw))


def labels(orders,bars):
    # Hypothetical 125 USDT per alternative. A skipped fill contributes zero.
    # Never use the value or availability of a future fill for today's choice.
    result=[]
    for o in orders:
        _,(_,paid,_,proceeds,_,_,left)=fill(bars[o.pair,o.time],125,o.capacity,POLICY,MARKETS[0])
        result.append((proceeds-paid)/125)
    returns=np.array(result)
    y=np.column_stack((returns,returns>0,np.clip(returns,-.01,.01)))
    return y-y.mean(0)


def fit(history,cutoff):
    if cutoff%DAY or utc(cutoff)[8:10]!="01":
        raise ValueError("Expected first day of forecast month")
    prior=[(x,y) for day,x,y in history if cutoff-365*DAY<=day<cutoff]
    if len(prior)<180:
        raise ValueError("Insufficient settled training days")
    x,y=(np.vstack(a) for a in zip(*prior))
    scale=np.sqrt(np.mean(x*x,axis=0)).clip(1e-8)
    z=np.clip(x/scale,-4,4)
    weights=np.linalg.solve(z.T@z+np.eye(x.shape[1])*len(x)*.1,z.T@y)
    return len(prior),scale,weights


def choose(x,laggard,model):
    _,scale,w=model
    scores=np.clip(x/scale,-4,4)@w
    if not np.isfinite(scores).all():
        raise ValueError("Invalid forecast")
    return [laggard,*np.argmax(scores,axis=0).tolist()],scores


def alternatives(data,ids,k,day,bars,*,origin):
    t=day+EVENING+STEP
    orders=[]
    for j,s in zip(ids,SYMBOLS,strict=True):
        cap=min(.01*np.quantile(data[4,j,k-96:k],.25),.02*data[4,j,k]/15)
        if not math.isfinite(cap) or cap<0:
            raise ValueError("Invalid capacity")
        o=Order(s+"USDT",t,float(data[0,j,k+1]),float(cap),EVENING_WEIGHT)
        bars[o.pair,t]=window(o,data,origin=origin)
        orders.append(o)
    return orders


def prepare(data,bars):
    original=np.load("data/flow_main.npy",mmap_mode="r")
    # Align warm-up dates with the quarter grid expected by window().
    start=stamp("2021-01-01")
    bad=set(EXCLUDED)
    with (REF/"2021_differences.csv").open(encoding="utf-8") as file:
        bad.update(stamp(r["time_utc"][:10]) for r in csv.DictReader(file))
    bad|={day+DAY for day in bad if day+DAY<FIRST}
    ids=[POOL.index(s) for s in SYMBOLS]
    if any(ASSETS[j]!=s for j,s in zip(ids,SYMBOLS,strict=True)):
        raise ValueError("Incompatible asset indices")
    history,choices,models=[],[],[]
    selections={r:[] for r in RULES}
    for day in range(TRAIN,LAST,DAY):
        if day>=FIRST and utc(day)[8:10]=="01":
            model=fit(history,day)
            models.extend([utc(day),model[0],name,scale,*w] for name,scale,w in
                          zip(FEATURES,model[1],model[2],strict=True))
        if day in bad:
            continue
        a,origin=(original,start) if day<FIRST else (data,ORIGIN)
        k=(day+EVENING-origin)//STEP
        block=a[:6,ids,k-97:k]
        if not np.isfinite(block).all():
            continue
        x,j=describe(block)
        if day>=FIRST:
            selected,scores=choose(x,j,model)
        orders=alternatives(a,ids,k,day,bars,origin=origin)
        if day>=FIRST:
            for rule,i in zip(RULES,selected,strict=True):
                if orders[i].capacity>=10:
                    selections[rule].append(orders[i])
            choices.extend([utc(day+EVENING),SYMBOLS[i],*scores[i],*(int(i==n) for n in selected)]
                           for i in range(len(SYMBOLS)))
        history.append((day,x,labels(orders,bars)))
        if utc(day)[5:10]=="12-31":
            print(utc(day),len(history),"settled dates",flush=True)
    model=fit(history,LAST)
    models.extend([utc(LAST),model[0],name,scale,*w] for name,scale,w in
                  zip(FEATURES,model[1],model[2],strict=True))
    save_csv(OUT/"models.csv","cutoff_utc days feature scale net win stable",models)
    save_csv(OUT/"choices.csv","decision_utc symbol forecast_net forecast_win forecast_stable "+" ".join(RULES),choices)
    return selections


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    selections=prepare(data,bars)
    plans={r:list(schedule(base,orders,True)) for r,orders in selections.items()}
    with (REF/"size.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="half_evening"}
    rows,trades,days=[],[],[]
    for label,left in (("full",FIRST),("recent",SPLIT)):
        for market in MARKETS[:2]:
            for rule,plan in plans.items():
                parts=[]
                result,log=evaluate(plan,trend,bars,market,left,parts=parts,size_rule=sizing("half_evening",set()))
                if result[9] or result[10]:
                    raise ValueError("Unsettled or blocked primary buy")
                if rule=="laggard":
                    ref=refs[label,market.label]
                    for i,key in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[i],float(ref[key]),abs_tol=1e-9):
                            raise ValueError(f"Account 16 mismatch {key}: {result[i]} vs {ref[key]}")
                    baseline=parts
                delta,robust=paired(baseline,parts)
                turnover=math.fsum(r[5] for r in log if r[1])
                rows.append([label,market.label,rule,*result[:7],turnover,delta,robust])
                days.extend([label,market.label,rule,*r] for r in parts)
                if label=="full":
                    trades.extend([market.label,rule,*r] for r in log)
                print(label,market.label,rule,*result[:2],*(f"{v:+.3%}" for v in
                      (*result[4:7],delta,robust)),flush=True)
    save_csv(OUT/"summary.csv","period market rule active wins losses net cagr dd evening_net "
             "evening_turnover relative ex3",rows)
    save_csv(OUT/"trades.csv","market rule day extra pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"days.csv","period market rule day type gain count",days)


if __name__=="__main__":
    run()
