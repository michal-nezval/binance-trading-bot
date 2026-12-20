"""Replay a delayed buy using only completed minutes. Never fill at an observed low."""
import csv
import math
from dataclasses import replace

import numpy as np

from daily_fit import OUT
from daily_frequency import extra_orders,merge,window
from daily_policy import EVENING_WEIGHT,TAKE
from daily_target import attribution,metrics
from exits import Exit,MARKETS
from market import STEP,utc
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from risk_replay import replay
from rotation_data import panel,POOL
from rotation_run import load
from strength_plan import generate

MINUTES=120
CASES=[("now",0.)]+[(mode,d) for mode in ("drop","turn") for d in (.0025,.005,.01,.02)]


def wait_for(closes,reference,mode,depth):
    """Return elapsed complete minutes. A recovery still has to be below the threshold."""
    if mode=="now":
        return 0
    if mode not in ("drop","turn") or not 0<depth<1 or not 0<reference<math.inf:
        raise ValueError("Invalid dip condition")
    prices=np.asarray(closes[:MINUTES])
    if not np.all(np.isfinite(prices)&(prices>0)):
        raise ValueError("Bad prices while waiting")
    valid=prices<=reference*(1-depth)
    if mode=="turn":
        valid[0]=False
        valid[1:] &= prices[1:]>prices[:-1]
    return int(valid.argmax()+1) if valid.any() else None


def plans(data):
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    orders,added=merge(base,(replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")))
    # Lock the same daily choice as account 13. Missed buys remain cash, with no hindsight fallback.
    inputs={}
    for t in sorted(added):
        o,=orders[t]
        a=POOL.index(o.pair[:-4])
        i=(t-ORIGIN)//STEP
        bars[o.pair,t]=window(o,data)
        inputs[t]=data[3,a,i-1],data[4,a,i-1]
    print("Validated evening windows",len(inputs),flush=True)
    for mode,depth in CASES:
        book=[]
        chosen={}
        for t,group in orders.items():
            if t not in added:
                book.append((t,[(o,bars[o.pair,t]) for o in group]))
                continue
            o,=group
            ref,previous=inputs[t]
            b=bars[o.pair,t]
            k=wait_for(b[:,3],ref,mode,depth)
            if k is None:
                continue
            # Keep original liquidity limits and tighten if the latest closed quarter is weaker.
            end=k//15*15
            volume=math.fsum(b[end-15:end,4]) if end else previous
            chosen[t]=k
            book.append((t,[(replace(o,capacity=min(o.capacity,.02*volume/15)),b)]))
        yield mode,depth,book,trend,added,chosen


def run():
    with (OUT/"targets.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"]):r for r in csv.DictReader(file)
              if r["rule"]=="evening" and float(r["target"])==TAKE}
    rows,log=[],[]
    baseline={}
    for mode,depth,book,trend,added,chosen in plans(panel()):
        overrides={**trend,**{t:Exit("extra",lead=30,target=TAKE,entry_wait=k) for t,k in chosen.items()}}
        dates={utc(t)[:10]:k for t,k in chosen.items()}
        for market in MARKETS[:2]:
            for label,start in (("full",FIRST),("recent",SPLIT)):
                stats,days,_,trades=replay(book,overrides,"stopped",market,start,LAST,
                                           reversal=Exit("time",lead=30))
                extra={d:v for d,v in days.items() if d in dates}
                supplied=[r for r in trades if r[1][:10] in dates]
                filled,bought,gross,fees,slip,net,limit=attribution(supplied,market)
                active=len({r[1][:10] for r in trades if r[3]>0})
                total=sum(start<=t<LAST for t in added)
                wins,losses,compounded,*_=metrics(extra)
                key=market.label,label
                if mode=="now":
                    ref=refs[key]
                    for field,value in (("active",active),("extra_net",compounded),("dd",stats[4]),
                                        ("cagr",stats[3]),("wins",metrics(days)[0])):
                        if not math.isclose(value,float(ref[field]),abs_tol=1e-10):
                            raise ValueError("Daily baseline changed: "+field)
                    baseline[key]=extra
                # Conditional comparison only. The original account could not know these dates.
                matched=math.prod(1+baseline[key][d] for d in extra)-1
                rows.append([mode,depth,*key,total,total-len(extra),len(extra)-filled,filled,wins,losses,
                             compounded,matched,gross,fees,slip,net,limit,active,metrics(days)[0],
                             stats[3],stats[4],stats[6]])
                if label=="full":
                    log.extend([mode,depth,market.label,r[0],r[1],dates[r[1][:10]],r[2],r[5],r[7],
                                r[-1],extra[r[1][:10]]] for r in supplied)
                    print(mode,depth,market.label,filled,wins,*(f"{v:+.2%}" for v in
                          (compounded,matched,stats[3])),flush=True)
    save_csv(OUT/"wait.csv","mode depth market period candidates missed skipped filled wins losses "
             "extra_net matched_original gross fees slippage pnl break_even_per_side "
             "active_days winning_days cagr dd unfinished",rows)
    save_csv(OUT/"wait_trades.csv","mode depth market pair entry_utc wait_min last_sale_utc paid "
             "reason pnl daily_net",log)


if __name__=="__main__":
    run()
