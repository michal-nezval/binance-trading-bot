"""Vary the strength threshold by ten percent without retuning the active account."""
import csv
import math
from dataclasses import replace

from btc_strength import strength
from exits import MARKETS
from market import STEP
from regime_test import FIRST,LAST,ORIGIN,entries
from report import save_csv
from risk_replay import FIELDS
from rotation_data import panel,POOL
from rotation_run import load
from spot_archive import ASSETS
from strength_plan import OUT,assemble,btc_closes,leaders,sized
from strength_replay import simulate


def run():
    a=panel()
    btc=a[3,POOL.index("BTC")]
    calendar,rev,mom=entries(a[:6,[POOL.index(x) for x in ASSETS]],ASSETS,btc)
    history=btc_closes(btc,ORIGIN)
    reversals={d:sized(a,g,False) for d,g in rev.items()}
    growth={d:leaders(a,ASSETS,d) for d in mom}
    flags={}
    for day in calendar:
        k=(day-ORIGIN)//STEP
        s=strength(history[k-1-30*96:k:96])
        if s.fixed and (s.week is None or s.month is None):
            raise ValueError("Incomplete history on growth day")
        flags[day]=s
    plans={}
    for level in (.9,1.,1.1):
        state={d:replace(s,scaled=s.fixed and min(s.week,s.month)>level) for d,s in flags.items()}
        plans[level]=assemble(state,reversals,growth,"both")
    bars=load(plans,a,False)
    with (OUT/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"]):r for r in csv.DictReader(file)
              if r["basket"]=="main" and r["rule"]=="both"}
    rows=[]
    for level,(orders,trend) in plans.items():
        for market in MARKETS[:2]:
            for label in ("full","skip_nov24"):
                stats,*_=simulate(orders,trend,bars,market,(label,FIRST,LAST))
                if level==1 and any(not math.isclose(x,float(refs[market.label,label][k]),abs_tol=1e-10)
                                    for k,x in zip(FIELDS.split(),stats,strict=True)):
                    raise ValueError("Threshold test and reference differ")
                rows.append([level,market.label,label,*stats])
                print(level,market.label,label,stats[0],*(f"{v:+.2%}" for v in stats[3:5]),flush=True)
    save_csv(OUT/"threshold.csv","level market period "+FIELDS,rows)


if __name__=="__main__":
    run()
