"""Milder versions of the existing sell-off entry between account 20's scheduled purchases."""
import csv
import math

import numpy as np

from blind import reconcile
from book_stress import profile,engine
from daily_policy import SYMBOLS,EVENING_WEIGHT,TAKE
from daily_shock import quarantined
from daily_switch import evaluate,schedule
from exits import MARKETS,Order,Exit
from market import STEP,stamp,utc
from midnight_profit import cases
from midnight_choice import OUT as REF
from minute_spot import MINUTE
from prior_size import sizing
from regime_minute import month
from report import save_csv
from spot_archive import ASSETS,DAY
from weekly_policy import allowed
from weekly_session import attribution
from weekly_windows import gaps

OUT=REF.parent/"reversals"
TRADABLE=("BTC",*SYMBOLS)
LEVELS={"three_quarters":(.75,4.),"half":(.5,4.),"volume":(1.,2.),"both":(.5,2.)}


def first_event(data,cut,multiple):
    """Yesterday plus today. Pick the first completed shock and rank only its contemporaries."""
    if data.shape!=(6,len(ASSETS),192) or not np.isfinite(data).all() or np.min(data[3])<=0:
        raise ValueError("Incomplete market window")
    close,volume=data[3:5]
    h=close[:,96:186]/close[:,92:182]-1
    four=close[:,96:186]/close[:,80:170]-1
    relative=h-h.mean(0)
    strength=np.maximum.reduce((-h/.08,-four/.10,-relative/.04))
    totals=np.cumsum(np.pad(volume,((0,0),(1,0))),axis=1)
    previous=(totals[:,96:186]-totals[:,:90])/96
    ratio=volume[:,96:186]/np.maximum(previous,1.)
    mask=(strength>=cut)&(ratio>=multiple)
    for j,a in enumerate(ASSETS):
        if a not in TRADABLE:
            mask[j]=False
    slots=np.flatnonzero(mask.any(0))
    if not len(slots):
        return None
    i=int(slots[0])
    j=int(np.argmax(np.where(mask[:,i],strength[:,i],-np.inf)))
    k=i+96
    # Wait one entire 15-minute bar before buying. The entry bar is excluded.
    v=volume[j,k+1]
    cap=min(.01*np.quantile(volume[j,k-96:k],.25),.02*v/15)
    return (i+2,ASSETS[j],float(cap),float(h[j,i]),float(four[j,i]),float(relative[j,i]),
            float(ratio[j,i]),bool(close[j,k+1]>close[j,k] and data[5,j,k+1]>.5*v))


def window(o,quarters):
    day=o.time//DAY*DAY
    m=utc(day)[:7]
    start=(o.time-stamp(m+"-01"))//MINUTE
    count=(day+DAY-STEP-o.time)//MINUTE+1
    raw=month(o.pair[:-4],m)[start:start+count]
    if len(raw)!=count or not np.isfinite(raw).all():
        raise ValueError("Missing execution history")
    op,hi,lo,cl,base,quote,_,buy=raw.T
    price=np.divide(quote,base,out=op.copy(),where=base>0)
    bars=np.column_stack((op,hi,lo,cl,quote,price,base,buy))
    reconcile(bars,quarters)
    return bars


def signals(data,names,origin,left,right,blocked,bars,*,levels=LEVELS):
    subset=data[:6,[names.index(a) for a in ASSETS]]
    orders={k:[] for k in levels}
    audit=[]
    for day in range(left,right,DAY):
        if day in blocked:
            continue
        k=(day-origin)//STEP
        for key in levels:
            cut,vol=LEVELS[key]
            event=first_event(subset[:,:,k-96:k+96],cut,vol)
            if not event:
                continue
            slot,a,cap,*metrics,confirmed=event
            t=day+slot*STEP
            j=ASSETS.index(a)
            o=Order(a+"USDT",t,float(subset[0,j,k+slot]),cap,EVENING_WEIGHT)
            orders[key].append((o,confirmed))
            audit.append([key,utc(t-STEP),utc(t),a,cap,*metrics,int(confirmed)])
            if (o.pair,t) not in bars:
                bars[o.pair,t]=window(o,subset[:,j,k+slot:k+95])
    return orders,audit


def merge(plan,events,wait,take=False):
    """At midnight choose whether the fallback is due. Primary orders always retain priority."""
    original={group[0][0]//DAY:group for group in plan}
    primary={t:b for group in plan for t,b,p in group if not p}
    rules={o.time:Exit("impulse",lead=30,target=TAKE if take else 0.) for o in events}
    option={g[0][0]//DAY:g for g in schedule(primary,events,True,policies=rules)}
    for day in original.keys()|option.keys():
        if ([t for t,_,p in original.get(day,[]) if not p]!=
                [t for t,_,p in option.get(day,[]) if not p]):
            raise ValueError("Primary schedule changed")
    calendar=[original.get(day) or option[day] for day in sorted(original.keys()|option.keys())]
    def select(day,last):
        if last is None or day-last//DAY>=6:
            return original.get(day)
        if last//DAY>=day:
            raise ValueError("Invalid previous purchase")
        if day-last//DAY>=wait:
            return option.get(day)
        return [r for r in original.get(day,[]) if not r[2]]
    return calendar,select


def control(stats,ref,weeks):
    if (not math.isclose(stats[3],float(ref["net"]),abs_tol=1e-8) or
            not math.isclose(stats[5],float(ref["dd"]),abs_tol=1e-8) or
            sum(w[6]>0 for w in weeks)!=int(ref["wins"])):
        raise ValueError("Different account 20 baseline")


def run(independent=False):
    dest=OUT/"independent" if independent else OUT
    dest.mkdir(exist_ok=True,parents=True)
    with (REF/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    params=profile()
    rows,trades,observations=[],[],[]
    for label,left,right,plan,trend,bars,data,names,origin in cases():
        if label=="december":
            break
        if label!="recent":
            blocked=quarantined()
            if label=="2021":
                from selloff_2021 import exclusions
                blocked=exclusions()
            choices,audit=signals(data,names,origin,left,right,blocked,bars,levels=("volume",) if independent else LEVELS)
            observations.extend([label,*r] for r in audit)
            print(label,{k:len(v) for k,v in choices.items()},flush=True)
        plans={"original":(plan,None)}
        for name,candidates in choices.items():
            for suffix,confirm,wait,take in (("",False,1,False),("_confirm",True,1,False),
                                             ("_late",False,3,False),("_target",False,1,True)):
                orders=[o for o,ok in candidates if not confirm or ok]
                plans[name+suffix]=merge(plan,orders,wait,take)
        for mode in MARKETS[:2]:
            book="stress" if mode.label=="thin" and label!="2021" else "original"
            executor=engine(book,params,{},trend,[])
            for key,(groups,selector) in plans.items():
                parts=[]
                stats,log=evaluate(groups,trend,bars,mode,left,right=right,parts=parts,
                           size_rule=sizing("half_evening",set()),select_day=selector,
                           allow_extra=None if selector else allowed("reserve"),reset_on_impulse=not independent,
                           base_executor=executor,extra_executor=executor)
                if stats[9] or stats[10]:
                    raise ValueError("Unsettled or conflicting trades")
                weeks=list(attribution(log,left,right))
                if key=="original":
                    control(stats,refs[label,mode.label],weeks)
                    baseline=stats[7]
                if stats[7]!=baseline:
                    raise ValueError("Missing primary signal")
                components=[]
                for kind in ("base","extra","impulse"):
                    gains=[r for _,k,r,n in parts if k==kind and n]
                    components.extend([len(gains),sum(x>0 for x in gains),math.prod(1+x for x in gains)-1])
                if not math.isclose(math.prod(1+x for x in components[2::3])-1,stats[3],abs_tol=1e-9):
                    raise ValueError("Components do not reconcile")
                prefix=[label,mode.label,key]
                rows.append([*prefix,stats[3],stats[4] if label!="2021" else "",stats[5],stats[6],
                             len(weeks),sum(w[6]>0 for w in weeks),sum(r[2]>168 for r in gaps(log)),*components])
                trades.extend([*prefix,*r] for r in log)
                if label=="full" and mode.label=="normal":
                    print(key,rows[-1][8],*components[-3:-1],f"{components[-1]:+.3%}",f"{stats[4]:+.3%}",flush=True)
    save_csv(dest/"signals.csv","dataset filter decision_utc entry_utc asset cap hour four relative multiple confirmed",observations)
    save_csv(dest/"summary.csv","period market rule net cagr dd extra_net weeks wins gaps primary primary_wins primary_net "
             "midnight midnight_wins midnight_net impulses impulse_wins impulse_net",rows)
    save_csv(dest/"trades.csv","period market rule day extra pair entry sale paid reason unsold pnl",trades)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--independent",action="store_true")
    run(parser.parse_args().independent)
