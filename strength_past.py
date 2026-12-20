"""Reproduce the fixed account on older data and a separate group of assets."""
import argparse
import csv
import math
import numpy as np

import blind
import early
import rsi_2021
from btc_strength import strength
from exits import MARKETS
from market import STEP,utc
from regime_test import FIRST,LAST,ORIGIN,entries
from report import save_csv
from risk_replay import FIELDS
from rotation_data import panel,POOL
from spot_archive import ASSETS,BLIND,DAY
from staging_replay import OUT as STAGING
from strength_plan import OUT,assemble,leaders,sized,btc_closes
from strength_replay import simulate
from strength_size import variants,raise_confirmed
from volatility_size import OUT as VOL


def check(name,a,assets,btc,origin,left,right,source,online):
    states,rev,mom=entries(a,assets,btc,origin,left,right)
    btc=btc_closes(btc,origin)
    flags={}
    growth={}
    for day in mom:
        k=(day-origin)//STEP
        flags[day]=strength(btc[k-1-30*96:k:96])
        if not flags[day].fixed:
            raise ValueError(f"{name} inconsistent trend gate on {utc(day)}")
        growth[day]=leaders(a,assets,day,origin,assets)
        if growth[day] is None or any(o.pair[:-4] not in states[day].leaders for o in growth[day]):
            raise ValueError("Unexpected growth order")
    reversals={d:sized(a,batch,False,origin,assets) for d,batch in rev.items()}
    models={r:assemble(flags,reversals,growth,r) for r in ("fixed","both")}
    models.update(variants(models["fixed"],models["both"]))
    strict,confirmed=models["both"]
    models["strict_boost"]=(raise_confirmed(strict,confirmed),confirmed)
    unique={(o.pair,t):o for orders,_ in models.values() for t,g in orders.items() for o in g}
    root=source.get("root",early.ROOT)
    missing=[o for o in unique.values() if not (root/f"{o.pair}-1m-{utc(o.time)[:10]}.zip").exists()]
    print(name,len(unique),"windows",len(missing),"new archives",flush=True)
    if online:
        early.download([("orders",list(unique.values()))],**source)
    bars={}
    for key,o in unique.items():
        day=o.time//DAY*DAY
        raw=early.archive((o.pair,day,False),**source)
        if name=="blind":
            window=blind.daily_window(o,raw)
            begin,end=(o.time-origin)//STEP,(day+DAY-STEP-origin)//STEP
            blind.reconcile(window,a[:,assets.index(o.pair[:-4]),begin:end])
        else:
            window,_=early.minutes(o,raw)
        bars[key]=window
    with ((STAGING/"summary.csv") if name=="blind" else (VOL/"checks.csv")).open(encoding="utf-8") as file:
        ref={r["market"]:r for r in csv.DictReader(file) if r["basket"]==name and
             (r.get("rule")=="available" or r.get("mode")=="early" and r["period"]=="full")}
    for rule,(orders,trend) in models.items():
        for market in MARKETS[:2]:
            stats,days,_,_=simulate(orders,trend,bars,market,("full",left,right))
            if market.label=="normal":
                dates={utc(t)[:10] for t in trend}
                save_csv(OUT/f"{name}_{rule}_days.csv","date trend return",
                         ([d,int(d in dates),r] for d,r in days.items()))
            if rule=="fixed" and any(not math.isclose(x,float(ref[market.label][k]),abs_tol=1e-10)
                                     for k,x in zip(FIELDS.split(),stats,strict=True)):
                raise ValueError(f"{name} reference mismatch")
            print(name,rule,market.label,len(trend),*(f"{x:+.2%}" for x in stats[2:5]),flush=True)
            yield [name,rule,market.label,len(trend),*stats]


def run(online):
    OUT.mkdir(exist_ok=True,parents=True)
    a=early.panel()
    result=list(check("early",a,early.EARLY,a[3,0],early.ORIGIN,early.START,early.END,{},online))
    a=np.load("data/flow_main.npy",mmap_mode="r")[:,:,:365*96]
    result.extend(check("2021",a,ASSETS,a[3,0],rsi_2021.ORIGIN,rsi_2021.BEGIN,FIRST,rsi_2021.SOURCE,online))
    data=panel()
    a=data[:6,[POOL.index(asset) for asset in BLIND]]
    result.extend(check("blind",a,BLIND,data[3,POOL.index("BTC")],ORIGIN,FIRST,LAST,blind.SOURCE,online))
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"checks.csv","basket rule market growth_days "+FIELDS,result)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
