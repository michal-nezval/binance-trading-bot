"""Use the first qualified BTC response from day three, with the account 19 fallback."""
import csv
import math
from dataclasses import replace

from btc_lead import execution_bars
from btc_lead_account import combine
from btc_lead_delay import delayed
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate
from exit_sensitivity import resample
from exits import MARKETS,Order
from market import utc,stamp
from minute_spot import MINUTE
from prior_size import sizing
from regime_minute import month
from regime_test import FIRST,LAST,SPLIT,START,END
from report import save_csv
from response_account import compare,take_profit
from response_check import selected,validate
from selloff_2021 import prepare
from spot_archive import DAY,months
from weekly_policy import allowed
from weekly_replay import activity,OUT as WEEKLY
from weekly_windows import inputs,gaps

OUT=WEEKLY/"opportunity"
SCENARIOS=(*MARKETS[:2],replace(MARKETS[0],label="late"))


def accept(t,kind,last):
    if kind=="extra":
        return allowed("reserve")(t,kind,last)
    if kind!="impulse" or (last is not None and last>t):
        raise ValueError("Invalid weekly decision")
    return last is None or t//DAY-last//DAY>=3


def opportunities(signals,bars,left,right):
    """Same BTC impulse time for the response, weakest and BTC purchases."""
    cache={}
    for r in signals:
        t=int(r["t"])
        if not left<=t<right:
            continue
        m=r["decision_utc"][:7]
        offset=(t-stamp(m+"-01"))//MINUTE
        for asset in {r["asset"],r["weakest"],"BTC"}:
            pair=asset+"USDT"
            series=execution_bars(month(asset,m),offset)
            bars.setdefault((pair,t),series)
            cache[t,asset]=Order(pair,t,series[0,0],float(r[asset]),EVENING_WEIGHT)
    yield "reserve",[]
    for direction in ("up","first"):
        events=[r for r in selected(signals,direction) if left<=int(r["t"])<right]
        for key in ("asset","weakest","BTC"):
            yield direction+"_"+key,[cache[int(r["t"]),r[key] if key!="BTC" else "BTC"] for r in events]


def datasets():
    plan,trend,bars=inputs()
    base={t:batch for group in plan for t,batch,p in group if not p}
    evening=[batch[0] for group in plan for t,batch,p in group if p]
    yield FIRST,LAST,base,trend,bars,evening
    base,trend,bars,evening,_,left,right=prepare(True)
    yield left,right,base,trend,bars,evening


def contributions(parts):
    result=[]
    for key in ("base","impulse","extra"):
        gains=[v for _,kind,v,n in parts if n and kind==key]
        result.extend([len(gains),sum(v>0 for v in gains),math.prod(1+x for x in gains)-1])
    return result


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    signals,_=validate()
    refs={}
    for path in ("continuous","extensions"):
        with (WEEKLY/(path+".csv")).open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                if r["rule"]=="reserve" and r["book"]=="original":
                    refs[r["market"],r["start"]]=r
    idx=resample(len(list(months(START,END))))
    results,ledger,stress=[],[],[]
    for start,right,base,trend,bars,evening in datasets():
        picks=dict(opportunities(signals,bars,start,right))
        for market in SCENARIOS:
            delay=3 if market.label=="late" else 1
            plans={k:take_profit(combine(base,evening,v,delay)) for k,v in picks.items()}
            for label,left in ((("full",FIRST),("recent",SPLIT)) if start==FIRST else (("2021",start),)):
                for key,plan in plans.items():
                    parts=[]
                    stats,log=evaluate(plan,trend,bars,market,left,right=right,parts=parts,
                                       allow_extra=accept,size_rule=sizing("half_evening",set()),
                                       extra_executor=delayed(delay))
                    if stats[9] or stats[10] or stats[7]!=sum(left<=t<right for t in base):
                        raise ValueError("Incomplete primary or residual position")
                    coverage,_=activity(log,left,right)
                    changes=contributions(parts)
                    if not math.isclose(math.prod(1+v for v in changes[2::3])-1,stats[3],abs_tol=1e-9):
                        raise ValueError("Unreconciled return components")
                    if key=="reserve":
                        baseline=parts
                        if left==start:
                            ref=refs["normal" if delay==3 else market.label,utc(start)[:10]]
                            if not math.isclose(stats[3],float(ref["net"]),abs_tol=1e-9):
                                raise ValueError("Account 19 changed")
                    if label=="full":
                        stress.append([market.label,key,*compare(baseline,parts,idx)])
                    if label!="recent":
                        types={d:k for d,k,v,n in parts if k!="base"}
                        ledger.extend([market.label,label,key,types[r[0]] if r[1] else "base",r[0],*r[2:]] for r in log)
                    spacing=list(gaps(log))
                    results.append([market.label,label,key,*stats[:7],*coverage,*changes,
                                    sum(h>168 for _,_,h in spacing),max(h for _,_,h in spacing)])
                    print(market.label,label,key,coverage[2],changes[3],*(f"{v:+.3%}" for v in
                          (stats[3 if label=="2021" else 4],stats[5],stats[6],changes[5])),flush=True)
        save_csv(OUT/"summary.csv","market period rule active wins losses net cagr dd extra_net weeks active_weeks "
                 "win_weeks loss_weeks max_idle empty_windows windows primary primary_wins primary_net "
                 "impulses impulse_wins impulse_net fallback fallback_wins fallback_net gaps_168 max_hours",results)
        save_csv(OUT/"trades.csv","market period rule kind day pair entry_utc last_sale_utc paid reason residual pnl",ledger)
        save_csv(OUT/"risk.csv","market rule delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",stress)


if __name__=="__main__":
    run()
