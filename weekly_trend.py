"""Extend one of the two BTC growth horizons while keeping account 20's primary orders."""
import csv
import math
from dataclasses import replace

import numpy as np

from book_stress import profile,engine
from btc_strength import strength
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate
from exits import MARKETS,Order
from market import STEP,utc
from midnight_choice import OUT as REF
from midnight_profit import cases
from prior_size import sizing
from report import save_csv
from spot_archive import DAY
from strength_plan import btc_closes
from weekly_policy import allowed
from weekly_reversals import TRADABLE,window,control
from weekly_session import attribution
from weekly_windows import gaps

OUT=REF.parent/"trend"
GROUPS=("fast","slow","relief","dip")
PICKS=("leader","btc")
EXITS={"day":{},"four":{"hold":210},"half":{"hold":690},
       "small":{"target":.006},"double":{"target":.012},"large":{"target":.024},
       "trail":{"trail":.025},"red6":{"stale":360},"red12":{"stale":720}}


def regime(closes):
    s=strength(closes)
    if s.week is None or s.month is None or s.allow("both"):
        return None
    week=(closes[-1]-closes[-8])/closes[-8]
    month=(closes[-1]-closes[0])/closes[0]
    if week>.05 and s.week>1:
        key="fast" if month>0 else "relief"
    elif month>.10 and s.month>1:
        key="slow" if week>0 else "dip"
    else:
        return None
    return key,float(week),float(month),float(s.week),float(s.month)


def candidates(plan,data,names,origin,bars):
    btc=btc_closes(data[3,names.index("BTC")],origin)
    indices=[names.index(a) for a in TRADABLE]
    for group in plan:
        t,b,policy=group[0]
        if not policy:
            continue
        if policy.name!="extra" or policy.hold!=1440 or t%DAY!=STEP:
            raise ValueError("Unexpected fallback policy")
        k=(t-STEP-origin)//STEP
        if k<31*96:
            raise ValueError("Incomplete history")
        state=regime(btc[k-1-30*96:k:96])
        if state is None:
            continue
        prior=data[3,indices,k-1-7*96]
        recent=data[3,indices,k-1]
        if not np.isfinite(prior).all() or np.min(prior)<=0 or not np.isfinite(recent).all() or np.min(recent)<=0:
            continue
        moves=dict(zip(TRADABLE,recent/prior-1))
        top=min(moves,key=lambda a:(-moves[a],a))
        for pick,a in (("leader",top),("btc","BTC")):
            if pick=="leader" and moves[a]<=0:
                continue
            j=names.index(a)
            cap=min(.01*np.quantile(data[4,j,k-96:k],.25),.02*data[4,j,k]/15)
            if not math.isfinite(cap) or cap<10:
                continue
            o=Order(a+"USDT",t,float(data[0,j,k+1]),float(cap),EVENING_WEIGHT)
            if (o.pair,t) not in bars:
                bars[o.pair,t]=window(o,data[:6,j,k+1:k+95])
            yield t,state,pick,o,float(moves[a])


def selector(plan,targets,policy,exit_key="day"):
    """Choose from information available at 00:15 UTC. Later primary signals force liquidation."""
    calendar={g[0][0]//DAY:g for g in plan}
    if len(calendar)!=len(plan) or policy not in ("between","replace","both"):
        raise ValueError("Invalid calendar")
    def select(day,last):
        group=calendar[day]
        t,b,p=group[0]
        if not p:
            return group
        if last is not None and last//DAY>=day:
            raise ValueError("Invalid last fill")
        due=last is None or day-last//DAY>=6
        if t in targets and (policy=="both" or due==(policy=="replace")):
            order=targets[t]
            if order.time!=t:
                raise ValueError("Unaligned trend order")
            changes={"target":0.,**EXITS[exit_key]}
            return [(t,[order],replace(p,name="impulse",**changes)),*group[1:]]
        return group if due else group[1:]
    return select


def components(parts,log):
    strategy={d:k for d,k,r,n in parts if k!="base"}
    batches=[]
    for key in ("base","extra","impulse"):
        gains=[r for _,kind,r,n in parts if n and kind==key]
        pnl=[r[-1] for r in log if r[5] and (strategy[r[0]] if r[1] else "base")==key]
        batches.extend([len(gains),sum(x>0 for x in gains),math.prod(1+x for x in gains)-1,
                        math.fsum(pnl),math.fsum(sorted(pnl)[:-3]) if len(pnl)>3 else None])
    return strategy,batches


def run(exits=False):
    dest=OUT/"exits" if exits else OUT
    dest.mkdir(exist_ok=True,parents=True)
    with (REF/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    params=profile()
    rows,trades,signals=[],[],[]
    for label,left,right,plan,trend,bars,data,names,origin in cases():
        if label=="december":
            break
        if label!="recent":
            plans={(g,p):{} for g in GROUPS for p in PICKS}
            for t,state,pick,o,move in candidates(plan,data,names,origin,bars):
                plans[state[0],pick][t]=o
                signals.append([label,utc(t),*state,pick,o.pair,move,o.capacity])
            print(label,{k:len(v) for k,v in plans.items()},flush=True)
        for mode in MARKETS[:2]:
            book="stress" if mode.label=="thin" and label!="2021" else "original"
            executor=engine(book,params,{},trend,[])
            policies=[("original","none","none",None)]
            if exits:
                targets=plans["fast","leader"]
                policies.extend(("fast","leader",k,selector(plan,targets,"between",k)) for k in EXITS)
            else:
                policies.extend((g,p,policy,selector(plan,targets,policy)) for (g,p),targets in plans.items()
                                for policy in ("between","replace","both"))
            for key,pick,policy,select in policies:
                parts=[]
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,parts=parts,
                                   size_rule=sizing("half_evening",set()),select_day=select,
                                   allow_extra=allowed("reserve") if select is None else None,
                                   reset_on_impulse=not exits and policy!="between",base_executor=executor,extra_executor=executor)
                if stats[9] or stats[10]:
                    raise ValueError("Unsettled order or schedule conflict")
                weeks=list(attribution(log,left,right))
                strategy,detail=components(parts,log)
                if not math.isclose(math.prod(1+x for x in detail[2::5])-1,stats[3],abs_tol=1e-8):
                    raise ValueError("Returns do not reconcile")
                primary=[(r[0],r[2],r[3]) for r in log if not r[1]]
                regular=[r[0] for r in log if r[1] and r[5] and strategy[r[0]]=="extra"]
                if key=="original":
                    control(stats,refs[label,mode.label],weeks)
                    baseline,dates=primary,regular
                if primary!=baseline or (exits or policy=="between") and regular!=dates:
                    raise ValueError("Changed protected purchase dates")
                prefix=[label,mode.label,key,pick,policy]
                rows.append([*prefix,stats[3],stats[4] if label!="2021" else "",stats[5],stats[6],
                             len(weeks),sum(w[6]>0 for w in weeks),sum(r[2]>168 for r in gaps(log)),*detail])
                trades.extend([*prefix,strategy[r[0]] if r[1] else "base",*r] for r in log)
                if label=="full" and mode.label=="normal" and (exits or policy=="between"):
                    print(key,pick,policy,*detail[-5:-3],round(detail[-2],2),round(stats[4]*100,3),flush=True)
        save_csv(dest/"signals.csv","dataset slot group week month week_score month_score pick pair change cap",signals)
        save_csv(dest/"summary.csv","period market group pick policy net cagr dd extra_net weeks wins gaps "
                 +" ".join(f"{k}_{m}" for k in ("primary","midnight","trend")
                           for m in ("days","wins","net","pnl","ex3")),rows)
        save_csv(dest/"trades.csv","period market group pick policy kind day extra pair entry sale paid reason unsold pnl",trades)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--exits",action="store_true")
    run(parser.parse_args().exits)
