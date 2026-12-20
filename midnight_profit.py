"""Vary take-profit only, preserving the midnight schedule, original stop and size."""
import csv
import math
import numpy as np

from dataclasses import replace
from book_stress import profile,engine
from daily_switch import evaluate
from exits import MARKETS
from market import STEP,utc
from midnight_extensions import sample
from midnight_risk import OUT,prepare
from prior_size import sizing
from regime_test import FIRST,SPLIT,LAST,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import DAY,ASSETS
from weekly_policy import allowed
from weekly_session import attribution
from december_check import prices,WARM
import rsi_2021 as old


TARGETS={"original":.006,"double":.012,"triple":.018,"quad":.024,"vol":None}


def variable(prior):
    """Half the root sum of squared 15-minute returns over the previous UTC day."""
    data=np.asarray(prior)
    if data.shape!=(4,96) or not np.isfinite(data).all() or np.min(data)<=0:
        raise ValueError("Need one complete UTC day")
    series=np.r_[data[0,0],data[3]]
    move=math.sqrt(float(np.square(np.diff(np.log(series))).sum()))
    return min(.024,max(.006,move*.5))


def policies(plan,data,names,origin,key):
    value=TARGETS[key]
    for group in plan:
        result=[]
        for t,b,p in group:
            if p is not None:
                if t%DAY!=STEP or p.name!="extra" or p.hold!=1440 or p.target!=.006:
                    raise ValueError("Unexpected midnight slot")
                o,=b
                k=(t-STEP-origin)//STEP
                if k<96 or (t-STEP-origin)%STEP:
                    raise ValueError("Incomplete lookback")
                target=value or variable(data[:4,names.index(o.pair[:-4]),k-96:k])
                p=replace(p,target=target)
            result.append((t,b,p))
        yield result


def cases():
    plan,trend,bars=prepare()
    data=panel()
    yield "full",FIRST,LAST,plan,trend,bars,data,POOL,ORIGIN
    yield "recent",SPLIT,LAST,plan,trend,bars,data,POOL,ORIGIN
    for past in (True,False):
        plan,trend,bars,left,right=sample(past)
        if past:
            data=np.load("data/flow_main.npy",mmap_mode="r")[:6,:,:365*96]
        else:
            data=prices(False)
        yield "2021" if past else "december",left,right,plan,trend,bars,data,ASSETS,old.ORIGIN if past else WARM


def run():
    params=profile()
    refs={}
    for file in ("summary","extensions"):
        with (OUT/(file+".csv")).open(encoding="utf-8") as f:
            refs.update({(r["period"],r["market"]):r for r in csv.DictReader(f) if r["rule"]=="original"})
    rows,trades=[],[]
    for label,left,right,plan,trend,bars,data,names,origin in cases():
        for mode in MARKETS[:2]:
            executor=None
            if label in ("full","recent"):
                executor=engine("stress" if mode.label=="thin" else "original",params,{},trend,[])
            for key in TARGETS:
                groups=list(policies(plan,data,names,origin,key))
                levels={utc(t)[:10]:p.target for group in groups for t,_,p in group if p}
                stats,log=evaluate(groups,trend,bars,mode,left,right=right,
                                   size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                                   base_executor=executor,extra_executor=executor)
                if stats[9] or stats[10]:
                    raise ValueError("Incomplete sale")
                weeks=list(attribution(log,left,right))
                extra=[r for r in log if r[1] and r[5]>0]
                if key=="original":
                    ref=refs[label,mode.label]
                    if (not math.isclose(stats[6],float(ref["extra_net"]),abs_tol=1e-10)
                            or len(extra)!=int(ref["entries"]) or sum(w[6]>0 for w in weeks)!=int(ref["wins"])):
                        raise ValueError("Reference changed")
                prefix=[label,mode.label,key]
                gain=math.fsum(max(0.,r[-1]) for r in extra)
                loss=math.fsum(max(0.,-r[-1]) for r in extra)
                rows.append([*prefix,stats[3],stats[4] if label in ("full","recent") else "",stats[5],stats[6],
                             len(weeks),sum(w[6]>0 for w in weeks),len(extra),sum(r[-1]>0 for r in extra),
                             gain,loss,gain-loss,min(r[-1]/r[5] for r in extra)])
                trades.extend([*prefix,levels[r[0]] if r[1] else "",*r] for r in log)
                print(*prefix,f"{stats[6]:+.3%}",rows[-1][8:11],flush=True)
    save_csv(OUT/"targets.csv","period market rule net cagr dd extra_net weeks wins entries profitable gains "
             "losses pnl worst",rows)
    save_csv(OUT/"target_trades.csv","period market rule target day extra pair entry sale paid reason unsold pnl",trades)


if __name__=="__main__":
    run()
