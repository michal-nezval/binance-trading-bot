"""Evening take-profit thresholds fixed at signal time. Offline replay only."""
import csv
import math
from dataclasses import replace

import numpy as np

from btc_lead_delay import calendar
from daily_policy import TAKE
from daily_switch import evaluate
from engine import Costs
from evening_time import OUT as TIMING
from exit_sensitivity import resample,sensitivity
from exits import MARKETS,fill
from market import STEP,utc
from prior_drop import cases
from prior_size import sizing
from regime_test import START,END
from report import save_csv
from spot_archive import months

OUT=TIMING.parent/"adaptive-target"
LEVELS=(.0045,TAKE,.009,.012,.018)
FIXED={str(round(10000*v)):v for v in LEVELS}


def forecast(closes,stop):
    """Project RMS 15m log returns over the 14 quarters until scheduled selling."""
    if not 97<=stop<=len(closes):
        raise ValueError("Incomplete history")
    prices=closes[stop-97:stop]
    if not np.isfinite(prices).all() or np.min(prices)<=0:
        raise ValueError("Invalid close")
    return math.sqrt(14*float(np.mean(np.diff(np.log(prices))**2)))


def signals(plan,data,names,origin):
    observed={}
    for group in plan:
        for t,batch,policy in group:
            if policy is None:
                continue
            order,=batch
            stop,tail=divmod(t-origin-STEP,STEP)
            if tail or t in observed:
                raise ValueError("Unaligned or duplicate observation")
            observed[t]=forecast(data[3,names.index(order.pair[:-4])],stop)
    return observed


def threshold(vol):
    if not math.isfinite(vol) or vol<0:
        raise ValueError("Invalid volatility")
    return min(LEVELS,key=lambda value:abs(value-.5*vol))


def change(plan,levels):
    return [[(t,batch,replace(p,target=levels[t]) if p else None)
             for t,batch,p in group] for group in plan]


def matched(plan,bars,observed,market):
    """Same purchase and same dollar budget for all exits. No account compounding."""
    costs=Costs(slip=market.slip)
    for group in plan:
        for t,batch,p in group:
            if not p:
                continue
            order,=batch
            bought=None
            for key,level in FIXED.items():
                _,(qty,paid,price,sold,i,reason,left)=fill(
                    bars[order.pair,t],125.,order.capacity,replace(p,target=level),market)
                if left or (bought is not None and bought!=(qty,paid,price)):
                    raise ValueError("Incomplete or unmatched execution")
                bought=qty,paid,price
                if paid:
                    gross=sold/costs.sell-paid/costs.buy
                    yield [market.label,utc(t)[:10],order.pair,observed[t],key,
                           int(level==threshold(observed[t])),paid,reason,i,gross,sold-paid]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with (TIMING/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    idx=resample(len(list(months(START,END))))
    rows,log,stress,fixed=[],[],[],[]
    for label,left,right,plan,trend,bars,observed in cases(signals):
        adaptive={t:threshold(x) for t,x in observed.items()}
        for mode in MARKETS[:2]:
            if label=="full":
                fixed.extend(matched(plan,bars,observed,mode))
                save_csv(OUT/"matched.csv","market day pair volatility bp adaptive paid reason last_minute gross net",fixed)
            for key in ("60","45","90","120","180","adaptive"):
                levels=adaptive if key=="adaptive" else dict.fromkeys(observed,FIXED[key])
                parts=[]
                result,ledger=evaluate(change(plan,levels),trend,bars,mode,left,right=right,
                                       parts=parts,size_rule=sizing("half_evening",set()))
                if result[9] or result[10]:
                    raise ValueError("Unsettled trades or missed primary")
                if key=="60":
                    base=calendar(parts)
                    for j,k in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[j],float(refs[label,mode.label][k]),abs_tol=1e-9):
                            raise ValueError("Reference mismatch "+k)
                extra=[v for _,kind,v,n in parts if kind=="extra" and n]
                rows.append([label,mode.label,key,*result[:7],len(extra),sum(v>0 for v in extra)])
                if label=="full":
                    log.extend([mode.label,key,*r] for r in ledger)
                    stress.append([mode.label,key,*sensitivity(base,calendar(parts),idx)])
                print(label,mode.label,key,result[1],*(f"{v:+.3%}" for v in
                      (result[4 if label in ("full","recent") else 3],result[5],result[6])),flush=True)
    save_csv(OUT/"summary.csv","period market rule active wins losses net cagr dd evening_net buys evening_wins",rows)
    save_csv(OUT/"ledger.csv","market rule day extra pair entry_utc last_sale_utc paid reason residual pnl",log)
    save_csv(OUT/"sensitivity.csv","market rule delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",stress)


if __name__=="__main__":
    run()
