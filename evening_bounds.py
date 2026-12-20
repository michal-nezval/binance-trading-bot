"""Unattainable selection ceilings on fixed evening dates. No orders or policy forecasts."""
from dataclasses import replace
import math

from daily_policy import SYMBOLS,EVENING
from evening_rank import alternatives
from exit_learning import OUT,REF,AGES
from exit_learning_audit import read
from exits import MARKETS,fill
from market import STEP,utc
from prior_drop import cases
from regime_test import ORIGIN
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import DAY


def grid():
    data=panel()
    ids=[POOL.index(s) for s in SYMBOLS]
    original={(r["market"],r["day"]):r for r in read(REF/"matched.csv") if r["rule"]=="original"}
    _,_,_,plan,_,_,_=next(cases())
    for group in plan:
        for t,batch,policy in group:
            if not policy:
                continue
            ref,=batch
            day=t//DAY*DAY
            bars={}
            date=utc(day)[:10]
            orders=alternatives(data,ids,(day+EVENING-ORIGIN)//STEP,day,bars,origin=ORIGIN)
            for o in orders:
                for market in MARKETS[:2]:
                    results=[]
                    for age in (0,*AGES):
                        _,(qty,paid,price,sold,i,reason,left)=fill(bars[o.pair,t],125.,o.capacity,
                                                                 replace(policy,close_age=age),market)
                        if left:
                            raise ValueError("Unsettled alternative")
                        if not age:
                            spent=paid
                        if paid!=spent:
                            raise ValueError("Changed purchase")
                        results.append(sold-paid)
                    if o.pair==ref.pair:
                        r=original[market.label,date]
                        if r["pair"]!=o.pair or not math.isclose(results[0],float(r["net"]),abs_tol=1e-8):
                            raise ValueError("Changed original trade")
                    yield [market.label,date,o.pair,int(o.pair==ref.pair),spent,*results]


def bounds(rows):
    """Keep an executed purchase mandatory if any choice filled, even when all lost."""
    days={}
    for _,day,pair,base,paid,*net in rows:
        batch=days.setdefault(day,{})
        if pair in batch or len(net)!=4 or not 0<=paid<=125.+1e-7:
            raise ValueError("Invalid outcome grid")
        batch[pair]=base,paid,net
    for day,batch in sorted(days.items()):
        if set(batch)!={s+"USDT" for s in SYMBOLS}:
            raise ValueError("Missing alternative")
        ref,=[r for flag,p,r in batch.values() if flag]
        available=[r for flag,p,r in batch.values() if p>0]
        same_size=all(math.isclose(p,125.,abs_tol=1e-8) for _,p,_ in batch.values())
        best_asset=max((r[0] for r in available),default=0.)
        joint=max((max(r) for r in available),default=0.)
        yield [day,len(available),same_size,ref[0],max(ref),best_asset,joint]


def run():
    raw=list(grid())
    save_csv(OUT/"hindsight-grid.csv","market day pair reference paid original hour two_hours three_hours",raw)
    rows=[]
    refs={r["market"]:r for r in read(OUT/"bounds.csv") if r["period"]=="full"}
    for market in refs:
        matched=list(bounds([r for r in raw if r[0]==market]))
        for k in ("full","equal","2022","2023","2024","2025","2026"):
            group=[r for r in matched if k=="full" or (k=="equal" and r[2]) or r[0].startswith(k)]
            sums=[math.fsum(r[i] for r in group) for i in range(3,7)]
            if k=="full" and not all(math.isclose(value,float(refs[market][name]),abs_tol=1e-7)
                                     for name,value in zip(("original","hindsight_only"),sums[:2])):
                raise ValueError("Timing bound changed")
            row=[market,k,len(group),sum(r[1]>0 for r in group),
                 sum(r[5]>0 for r in group),sum(r[6]>0 for r in group),*sums]
            rows.append(row)
            print(*[round(v,2) if isinstance(v,float) else v for v in row],flush=True)
    save_csv(OUT/"hindsight.csv","market period dates buys asset_positive joint_positive original time_only "
             "asset_only joint",rows)


if __name__=="__main__":
    run()
