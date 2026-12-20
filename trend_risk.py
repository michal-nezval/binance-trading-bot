"""Separate the cost of a failed supplemental trend from later risk reductions."""
import math
from datetime import date

import numpy as np

from book_stress import profile,engine
from daily_switch import evaluate
from engine import CAPITAL
from exits import MARKETS
from market import STEP,utc
from midnight_profit import cases
from prior_drop import drawdown
from prior_size import sizing
from report import save_csv
from spot_archive import DAY
from weekly_policy import allowed
from weekly_session import attribution
from weekly_trend import OUT as ROOT,candidates,components,selector
from weekly_trend_audit import read,index
from weekly_windows import gaps

OUT=ROOT/"risk"
RULES=("original","shared","separate","cooldown","own_cooldown","range","drawdown","volatility")


def risks(yesterday):
    a=np.asarray(yesterday)
    if (a.shape!=(4,96) or not np.isfinite(a).all() or np.min(a)<=0
            or np.any(a[1]<np.maximum(a[0],a[3])) or np.any(a[2]>np.minimum(a[0],a[3]))):
        raise ValueError("Invalid completed day")
    _,high,low,close=a
    log=np.diff(np.log(np.r_[a[0,0],close]))
    return dict(range=float(1-low.min()/high.max()),drawdown=drawdown(high,low),
                volatility=math.sqrt(float(log@log)))


def prepare(plan,data,names,origin,bars):
    targets={}
    flags={}
    for t,state,pick,o,move in candidates(plan,data,names,origin,bars):
        if state[0]!="fast" or pick!="leader":
            continue
        k=(t-STEP-origin)//STEP
        targets[t]=o
        flags[t]=risks(data[:4,names.index(o.pair[:-4]),k-96:k])
    return targets,flags


def policy(plan,targets,flags,rule):
    if rule not in RULES:
        raise ValueError("Unknown trend risk gate")
    if rule=="original":
        return dict(allow_extra=allowed("reserve"))
    if rule in ("range","drawdown","volatility"):
        targets={t:o for t,o in targets.items() if flags[t][rule]<.08-1e-12}
    return dict(select_day=selector(plan,targets,"between","large"),reset_on_impulse=False,
                independent_impulse=rule in ("separate","own_cooldown"),
                skip_impulse_after_stop=rule in ("cooldown","own_cooldown"))


def affected(shared,independent):
    """Keep actual P&L effects separate from the direct loss of each stop."""
    earlier={}
    independent_main={(r[0],r[2]):r for r in independent if not r[1]}
    for day,extra,pair,entry,sale,paid,reason,remaining,gain,kind in shared:
        if kind=="impulse" and reason=="stop":
            earlier.setdefault(pair,[]).append((day,gain))
        if extra or pair not in earlier:
            continue
        previous=next((x for x in reversed(earlier[pair]) if x[0]<day),None)
        if previous is None:
            continue
        d,x=previous
        lag=(date.fromisoformat(day)-date.fromisoformat(d)).days
        if 1<=lag<=7:
            base=independent_main[day,pair]
            yield [d,pair,x,day,lag,paid,base[5],gain,base[8],base[8]-gain]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    refs={index(r):r for r in read("summary",ROOT/"exits")}
    params=profile()
    rows,trades,signals,impact=[],[],[],[]
    for label,left,right,plan,trend,bars,data,names,origin in cases():
        if label=="december":
            break
        if label!="recent":
            targets,flags=prepare(plan,data,names,origin,bars)
            signals.extend([label,utc(t),o.pair,*flags[t].values()] for t,o in targets.items())
        for mode in MARKETS[:2]:
            book="stress" if mode.label=="thin" and label!="2021" else "original"
            executor=engine(book,params,{},trend,[])
            logs={}
            for rule in RULES:
                parts=[]
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,parts=parts,
                                   size_rule=sizing("half_evening",set()),base_executor=executor,
                                   extra_executor=executor,**policy(plan,targets,flags,rule))
                if stats[9] or stats[10]:
                    raise ValueError("Unsettled order or schedule conflict")
                weeks=list(attribution(log,left,right))
                strategy,detail=components(parts,log)
                if not math.isclose(math.prod(1+x for x in detail[2::5])-1,stats[3],abs_tol=1e-8):
                    raise ValueError("Returns do not reconcile")
                ledger=logs[rule]=[[*r,strategy[r[0]] if r[1] else "base"] for r in log]
                regular=[(r[0],r[2],r[3]) for r in ledger if r[9]!="impulse"]
                if rule=="original":
                    orders=regular
                    baseline=stats[3]
                if orders!=regular:
                    raise ValueError("Changed original orders")
                if rule in ("original","shared"):
                    key=("original","none","none") if rule=="original" else ("fast","leader","large")
                    ref=refs[(label,mode.label,*key)]
                    for x,k in ((stats[3],"net"),(stats[5],"dd"),(detail[-2],"trend_pnl")):
                        if not math.isclose(x,float(ref[k]),abs_tol=1e-8):
                            raise ValueError("Incorrect reference "+k)
                prefix=[label,mode.label,rule]
                rows.append([*prefix,stats[3],stats[4] if label!="2021" else "",stats[5],stats[6],
                             len(weeks),sum(w[6]>0 for w in weeks),sum(r[2]>168 for r in gaps(log)),
                             CAPITAL*(stats[3]-baseline),*detail])
                trades.extend([*prefix,*r] for r in ledger)
                if mode.label=="normal":
                    print(*prefix,detail[-5],round(detail[-2],2),round(rows[-1][10],2),flush=True)
            impact.extend([label,mode.label,*r] for r in affected(logs["shared"],logs["separate"]))
        save_csv(OUT/"summary.csv","period market rule net cagr dd extra_net weeks wins gaps account_delta "
                 +" ".join(f"{k}_{m}" for k in ("primary","midnight","trend")
                           for m in ("days","wins","net","pnl","ex3")),rows)
        save_csv(OUT/"signals.csv","dataset slot pair range drawdown volatility",signals)
        save_csv(OUT/"trades.csv","period market rule day extra pair entry sale paid reason unsold pnl kind",trades)
        save_csv(OUT/"stops.csv","period market stop_day pair loss primary_day lag shared_paid separate_paid "
                 "shared_pnl separate_pnl change",impact)


if __name__=="__main__":
    run()
