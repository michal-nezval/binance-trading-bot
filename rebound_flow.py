"""Test confirmation during the already scheduled 15-minute wait after an hourly drop."""
from dataclasses import dataclass
from pathlib import Path
import csv
import math

import numpy as np

from breadth import PERIODS
from daily_frequency import OUT as PRIOR,extra_orders,merge,window
from exits import Exit,MARKETS
from market import STEP,utc
from regime_test import ORIGIN
from report import save_csv
from risk_replay import FIELDS,replay
from rotation_data import POOL,panel
from rotation_run import load
from strength_plan import generate

OUT=Path("reports/rebound_flow")
RULES=("all","green","buyers","recovery","turn","absorb","trend")


@dataclass(frozen=True)
class Evidence:
    change: float
    before: float
    after: float
    bounce: float
    relative: float
    day: float

    def accept(self,rule):
        if rule=="all":
            return True
        if rule=="green":
            return self.change>0
        if rule=="buyers":
            return self.after>.5
        if rule=="recovery":
            return self.after>.5 and self.change>0
        if rule=="turn":
            return self.before<.5<self.after and self.change>0
        if rule=="absorb":
            return self.after<.5 and self.change>0 and self.bounce>=.5
        if rule=="trend":
            return self.day>0 and self.after>.5 and self.change>0
        raise ValueError(rule)


def observe(a,i):
    """The latest usable candle is i-1. Price and turnover of i are unknown."""
    if i<98 or i>a.shape[1]:
        raise ValueError("Incomplete history")
    _,high,low,close,volume,buy=a[:6]
    if not np.isfinite(a[:6,i-98:i]).all() or min(volume[i-2:i])<=0:
        raise ValueError("Invalid observations")
    span=high[i-1]-low[i-1]
    return Evidence(close[i-1]/close[i-2]-1,buy[i-2]/volume[i-2],buy[i-1]/volume[i-1],
                    (close[i-1]-low[i-1])/span if span else 0.,
                    volume[i-1]/volume[i-2],close[i-2]/close[i-98]-1)


def plans(a):
    plans={}
    metrics=[]
    for level in (2,3,4):
        orders=list(extra_orders(a,"dip"+str(level)))
        features={}
        for o in orders:
            i=(o.time-ORIGIN)//STEP
            obs=observe(a[:,POOL.index(o.pair[:-4])],i)
            features[o.time]=obs
            metrics.append([level,utc(o.time),o.pair,*vars(obs).values()])
        for rule in RULES:
            plans[level,rule]=[o for o in orders if features[o.time].accept(rule)]
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"signals.csv","drop planned_utc pair change before after bounce relative day",metrics)
    return plans


def run():
    a=panel()
    base,trend=generate(a)["main","both"]
    bars=load({"base":(base,trend)},a,False)
    variants=plans(a)
    unique={(o.pair,o.time):o for orders in variants.values() for o in orders}
    print("Distinct windows",len(unique),flush=True)
    for key,o in sorted(unique.items(),key=lambda x:x[0][1]):
        bars[key]=window(o,a)
    with (PRIOR/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["rule"],r["market"],r["period"]):r for r in csv.DictReader(file)}
    rows,ledger=[],[]
    for (level,rule),extra in variants.items():
        combined,added=merge(base,extra)
        alone={o.time:[o] for o in extra}
        for model,orders,override in (("alone",alone,{}),("combined",combined,trend)):
            book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
            for market in MARKETS[:2]:
                for period,left,right in PERIODS[1:]:
                    stats,days,decisions,trades=replay(book,override,"stopped",market,left,right,
                                                       reversal=Exit("time",lead=30))
                    if model=="combined" and rule=="all":
                        ref=refs["dip"+str(level),market.label,period]
                        if any(not math.isclose(x,float(ref[k]),abs_tol=1e-10)
                               for k,x in zip(FIELDS.split(),stats,strict=True)):
                            raise ValueError("Original dip strategy changed")
                    signal_dates={utc(t)[:10] for t in (added if model=="combined" else alone)}
                    bonus=math.prod(1+x for d,x in days.items() if d in signal_dates)-1
                    displaced=sum(left<=t<right and t not in orders for t in base) if model=="combined" else 0
                    rows.append([level,rule,model,market.label,period,*stats,bonus,displaced])
                    if period=="full":
                        ledger.extend([level,rule,model,market.label,d[0],r[0],int(d[0][:10] in signal_dates),
                                       r[3],r[5],r[7],r[-1]] for d,r in zip(decisions,trades,strict=True))
                        if market.label=="normal":
                            print(level,rule,model,stats[1],*(f"{x:+.2%}" for x in (stats[3],stats[4],bonus)),flush=True)
    save_csv(OUT/"summary.csv","drop rule model market period "+FIELDS+" extra_compounded displaced",rows)
    save_csv(OUT/"trades.csv","drop rule model market planned_utc pair extra qty paid reason pnl",ledger)


if __name__=="__main__":
    run()
