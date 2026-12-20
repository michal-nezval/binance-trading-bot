"""Reprice account 16 with a frozen, recent book sample. No historical book is inferred."""
import csv
import math
import sqlite3
from collections import defaultdict
from contextlib import closing
from dataclasses import replace
from pathlib import Path

import numpy as np

from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import schedule,evaluate
from depth_preview import snapshots
from engine import CAPITAL,Costs
from exits import MARKETS,simulate
from liquidity import DEPTH_SHARE,MAX_SPREAD,turnover_reserve,VOLUME_SHARE
from market import STEP,stamp,utc
from prior_size import sizing
from regime_test import FIRST,SPLIT,ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from rotation_run import load
from selloff_replay import OUT as REF
from spot_archive import ASSETS
from strength_plan import generate

OUT=Path("reports/daily/book-stress")
CUTOFF=stamp("2026-12-19")+37*STEP
RULES=("original","prior","depth","spread","both","stress")


def capture():
    path=OUT/"sample.csv"
    if path.exists():
        return
    with closing(sqlite3.connect("file:data/reversal-v2.sqlite3?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        rows=[]
        for now,batch in snapshots(db,CUTOFF):
            for name,b in batch.items():
                depth=DEPTH_SHARE*min(b.depth(b.bids),b.depth(b.asks))
                rows.append([now,name,b.spread,depth,b.volume*VOLUME_SHARE/15,b.capacity()])
    if not rows:
        raise ValueError("Frozen snapshot range unavailable")
    save_csv(path,"observed_ms asset spread depth_limit turnover_limit capacity",rows)


def profile():
    capture()
    series=defaultdict(list)
    with (OUT/"sample.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            t=int(r["observed_ms"])
            s,d,v,c=(float(r[k]) for k in ("spread","depth_limit","turnover_limit","capacity"))
            if not (0<t<CUTOFF and 0<=s<1 and 0<d<math.inf and 0<=v<math.inf
                    and math.isclose(c,0. if s>MAX_SPREAD else min(d,v),abs_tol=1e-7)):
                raise ValueError("Invalid book sample")
            series[r["asset"]].append((t,s,d,v,c))
    times=[x[0] for x in series["BTC"]]
    if set(series)!=set(ASSETS) or not times or times!=sorted(set(times)):
        raise ValueError("Missing or repeated book batch")
    rows=[]
    params={}
    for asset in ASSETS:
        if [x[0] for x in series[asset]]!=times:
            raise ValueError("Unmatched book clocks")
        _,spread,depth,turn,cap=np.array(series[asset]).T
        typical,wide=np.quantile(spread,[.5,.9])
        low,median=np.quantile(depth,[.1,.5])
        params[asset]=(median,typical,low,wide)
        rows.append([asset,utc(times[0]),utc(times[-1]),len(times),typical*1e4,wide*1e4,median,low,
                     np.median(turn),np.median(cap),sum(spread>MAX_SPREAD),
                     sum((depth<turn)&(spread<=MAX_SPREAD)),sum((depth>=turn)&(spread<=MAX_SPREAD))])
    save_csv(OUT/"book.csv","asset start_utc last_utc observations spread_bp wide_bp median_depth "
             "low_depth median_turnover median_capacity blocked depth_bound turnover_bound",rows)
    return params


def limits(data,o,kind):
    """Reconstruct each paper limit at the instant a purchase is due."""
    i=(o.time-ORIGIN)//STEP
    vol=data[4,POOL.index(o.pair[:-4]),i-98:i]
    before=turnover_reserve(vol[:-1])
    through=turnover_reserve(vol[1:])
    current=vol[-1]*VOLUME_SHARE/15
    cap=min(before if kind=="reversal" else through,current)
    if not math.isclose(o.capacity,cap,abs_tol=1e-7):
        raise ValueError("Replay and paper limits disagree for "+o.pair+" "+utc(o.time))
    return min(before,current) if kind=="evening" else cap


def crossed(bars,k,spread):
    """Assume minute prices are midpoints. Pay half-spread on each side as extra friction."""
    if not 0<=spread<1 or not 0<=k<len(bars):
        raise ValueError("Invalid spread or execution minute")
    if not spread:
        return bars
    b=np.array(bars,dtype=float,copy=True)
    b[:,:4]*=1-spread*.5
    b[:,5]*=1-spread*.5
    b[k,5]=bars[k][5]*(1+spread*.5)
    return b


def engine(rule,params,old,trend,audit):
    if rule not in RULES:
        raise ValueError("Unknown stress scenario")
    def execute(groups,policy,market,*,budget,capital,record):
        (t,orders),=groups
        if policy.retry or policy.add or policy.entry_wait:
            raise ValueError("One entry per pair required")
        batch,details=[],[]
        kind="evening" if policy.name=="extra" else "growth" if t in trend else "reversal"
        cost=Costs(slip=market.slip)
        for o,b in orders:
            med,sp,low,wide=params[o.pair[:-4]]
            depth=low if rule=="stress" else med if rule in ("depth","both") else math.inf
            spread=wide if rule=="stress" else sp if rule in ("spread","both") else 0.
            if rule=="prior":
                o=replace(o,capacity=old[o.pair,t])
            planned=capital*o.weight
            available=budget(capital,o.weight,o.capacity,cost.buy)
            historical=min(available,o.capacity*cost.buy)
            # Book depth limits the last fill, never the RSI guard on the original turnover.
            cap=0. if spread>MAX_SPREAD else min(o.capacity,depth)
            batch.append((replace(o,weight=available/capital,capacity=cap),crossed(b,market.delay,spread)))
            details.append([kind,o.pair,utc(t),planned,available,historical,min(available,cap*cost.buy)])
        result=simulate([(t,batch)],policy,market,capital=capital,record=record)
        for row,trade in zip(details,result[1],strict=True):
            if trade[5]>row[-1]+1e-7:
                raise ValueError(f"Exceeded depth or volume budget: {row} vs {trade}")
            audit.append([*row,trade[5],trade[-1]])
        return result
    return execute


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    params=profile()
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    plan=list(schedule(base,evening,True))
    old={}
    diffs=[]
    for session in plan:
        for t,batch,policy in session:
            kind="evening" if policy else "growth" if t in trend else "reversal"
            for o in batch:
                prior=old[o.pair,t]=limits(data,o,kind)
                if not math.isclose(prior,o.capacity,abs_tol=1e-7):
                    diffs.append([o.pair,utc(t),prior,o.capacity])
    save_csv(OUT/"limits.csv","pair planned_utc old_usdt aligned_usdt",diffs)
    print("Limits checked",len(old),"changed",len(diffs),flush=True)
    with (REF/"size.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"]):r for r in csv.DictReader(file) if r["rule"]=="half_evening"}
    rows,log=[],[]
    for label,left in (("full",FIRST),("recent",SPLIT)):
        for market in MARKETS[:2]:
            for rule in RULES:
                audit=[]
                executor=engine(rule,params,old,trend,audit)
                result,ledger=evaluate(plan,trend,bars,market,left,base_executor=executor,extra_executor=executor,
                                       size_rule=sizing("half_evening",set()))
                if rule=="original":
                    for j,key in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[j],float(refs[label,market.label][key]),abs_tol=1e-9):
                            raise ValueError("Account 16 mismatch "+key)
                if len(audit)!=len(ledger) or result[9] or result[10]:
                    raise ValueError("Incomplete audit")
                primary=[r for r in audit if r[0]!="evening"]
                totals=[math.fsum(r[i] for r in primary) for i in range(3,8)]
                capped=sum(r[6]+1e-7<r[5] for r in primary)
                rows.append([label,market.label,rule,*result[:7],len(primary),capped,*totals])
                if label=="full":
                    log.extend([market.label,rule,*r] for r in audit)
                print(label,market.label,rule,result[1],capped,*(f"{v:+.3%}" for v in
                      (result[4],result[5],totals[-1]/totals[0])),flush=True)
    save_csv(OUT/"summary.csv","period market rule active wins losses net cagr dd evening_net "
             "primary capped planned guarded turnover book paid",rows)
    save_csv(OUT/"trades.csv","market rule kind pair planned_utc planned guarded turnover book paid pnl",log)


if __name__=="__main__":
    run()
