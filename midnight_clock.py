"""Re-price the same potential midnight trades at fixed times before the next signal."""
import csv
import math
from collections import defaultdict
from dataclasses import replace

from book_stress import crossed,profile
from engine import CAPITAL
from exits import MARKETS,fill
from liquidity import MAX_SPREAD
from market import utc
from midnight_profit import cases
from midnight_costs import OUT
from report import save_csv

DELAYS=tuple(range(1,15))
CONTROL=(1,12)


def schedules():
    planned=defaultdict(set)
    with (OUT/"orders.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["rule"]=="original":
                planned[r["period"],r["market"]].add(r["entry"][:10])
    return planned


def isolated(raw,o,policy,mode,k,depth=math.inf,spread=0.):
    if (k not in DELAYS or mode.delay!=1 or policy.hold!=1440 or
            policy.switch_signal is not None and policy.switch_signal<=k):
        raise ValueError("Invalid clock or primary conflict")
    cap=min(depth,o.capacity) if spread<=MAX_SPREAD else 0.
    _,r=fill(crossed(raw,k,spread),CAPITAL*.0125,cap,replace(policy,entry_wait=k-1),mode)
    if r[-1] or r[1]>CAPITAL*.0125+1e-8:
        raise ValueError("Unsettled isolated position")
    return r[1],r[3]-r[1],r[5]


def summary(rows):
    if not rows:
        raise ValueError("Missing comparisons")
    diff=[r[-1] for r in rows]
    paired=[r for r in rows if r[5]>0 and r[8]>0]
    return [len(rows),len(paired),sum(r[9]>0 for r in rows),sum(x>1e-8 for x in diff),
            sum(x< -1e-8 for x in diff),math.fsum(r[6] for r in rows),math.fsum(r[9] for r in rows),
            math.fsum(diff),math.fsum(sorted(diff)[:-3]) if len(rows)>3 else None,
            math.fsum(r[-1] for r in paired)]


def run():
    params=profile()
    dates=schedules()
    results=[]
    all_rows=[]
    for label,left,right,plan,trend,bars,*_ in cases():
        if label=="december":
            break
        for mode in MARKETS[:2]:
            planned=dates[label,mode.label]
            grouped=defaultdict(list)
            for group in plan:
                t,batch,p=group[0]
                if not p or not left<=t<right:
                    continue
                o,=batch
                day=utc(t)[:10]
                scheduled=int(day in planned)
                raw=bars[o.pair,t]
                limits=params[o.pair[:-4]][2:] if mode.label=="thin" and label!="2021" else ()
                base=isolated(raw,o,p,mode,1,*limits)
                for k in (DELAYS if scheduled else CONTROL):
                    trial=isolated(raw,o,p,mode,k,*limits) if k!=1 else base
                    row=[day,o.pair,*base,*trial,trial[1]-base[1]]
                    grouped[scheduled,k].append([label,mode.label,scheduled,*row])
                    all_rows.append([label,mode.label,scheduled,15+k,*row])
            if len(grouped[1,1])!=len(planned):
                raise ValueError("Schedule could not be reproduced")
            for (s,k),rows in sorted(grouped.items()):
                values=summary(rows)
                results.append([label,mode.label,s,k+15,*values])
                if k==12:
                    print(label,mode.label,s,values,flush=True)
    save_csv(OUT/"clock.csv","period market scheduled minute days both wins better worse original pnl delta ex3 paired",results)
    save_csv(OUT/"clock_trades.csv","period market scheduled minute day pair old_paid old_pnl old_reason "
             "paid pnl reason delta",all_rows)


if __name__=="__main__":
    run()
