"""Replay the same primary budgets against each observed pair of adjacent book depths."""
from collections import defaultdict
from dataclasses import replace
import csv
import math
import numpy as np

from book_retry import slices
from book_stress import OUT
from engine import Costs
from exits import MARKETS,Exit,fill
from market import STEP,utc
from report import save_csv
from rotation_data import panel
from rotation_run import load
from spot_archive import ASSETS
from strength_plan import generate


def paired_snapshots(rows):
    slots=defaultdict(dict)
    for r in rows:
        t=int(r["observed_ms"])
        if t%STEP>=120000:
            continue
        book=slots[t//STEP*STEP].setdefault(t,{})
        if r["asset"] in book:
            raise ValueError("Repeated book observation")
        book[r["asset"]]=(float(r["depth_limit"]),float(r["spread"]))
    for slot,records in sorted(slots.items()):
        first=min(records)
        if first-slot>=60000:
            continue
        second=next((t for t in sorted(records) if t-slot>=60000 and t-first>=30000),None)
        if second and set(records[first])==set(records[second])==set(ASSETS):
            yield slot,first,second,records[first],records[second]


def compare(o,bars,market,policy,budget,first,second):
    """Same first minute, budget and stop. Return only the effect of a second purchase."""
    limit=budget/Costs(slip=market.slip).buy
    depth,spread=first
    if limit-depth<10 or depth<10:
        return None
    b,retry=slices(bars,market,policy,depth,spread,limit,True,next_book=second)
    if not retry:
        return None
    pieces=[]
    _,later=fill(b,budget,limit,replace(policy,retry=True),market,partial_log=pieces)
    if not pieces:
        return None
    a,_=slices(bars,market,policy,depth,spread,limit,False)
    _,before=fill(a,budget,limit,policy,market)
    (i,qty,spent),=pieces
    if (i!=1 or qty<=0 or spent>=0 or before[-1] or later[-1] or later[1]>budget+1e-7
            or -spent>second[0]*Costs(slip=market.slip).buy+1e-7
            or not math.isclose(before[1]-spent,later[1],abs_tol=1e-7)):
        raise ValueError("Unmatched entry, overfill or unfinished exit")
    return -spent,(later[3]-later[1])-(before[3]-before[1])


def run():
    with (OUT/"sample.csv").open(encoding="utf-8") as file:
        pairs=list(paired_snapshots(csv.DictReader(file)))
    if not pairs:
        raise ValueError("Missing complete snapshot pairs")
    with (OUT/"trades.csv").open(encoding="utf-8") as file:
        budgets={(r["market"],r["planned_utc"],r["pair"]):float(r["turnover"]) for r in csv.DictReader(file)
                 if r["rule"]=="original" and r["kind"]!="evening"}
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    outcomes,details=[],[]
    for mode in MARKETS[:2]:
        mode=replace(mode,delay=0)
        for slot,t,u,first,second in pairs:
            results=[]
            for when,orders in base.items():
                policy=trend.get(when,Exit("time",lead=30))
                for o in orders:
                    a=o.pair[:-4]
                    budget=budgets[mode.label,utc(when),o.pair]
                    result=compare(o,bars[o.pair,when],mode,policy,budget,first[a],second[a])
                    if result:
                        results.append((utc(when),o.pair,*result))
            gains=sorted(x[-1] for x in results)
            outcomes.append([mode.label,utc(slot),t,u,len(results),sum(r[1]=="ADAUSDT" for r in results),
                             math.fsum(x[-2] for x in results),math.fsum(gains),math.fsum(gains[:-3]),
                             math.fsum(x[-1] for x in results if x[0]>="2025")])
            details.extend([mode.label,utc(slot),*r] for r in results)
        current=[r for r in outcomes if r[0]==mode.label]
        print(mode.label,len(current),"pairs of books")
        for name,i in (("retries",4),("ADA",5),("net",-3),("ex3",-2),("recent",-1)):
            x=np.array([r[i] for r in current])
            print(name,np.round(np.quantile(x,[0,.1,.5,.9,1]),2),sum(x>0),flush=True)
    save_csv(OUT/"paired.csv","market slot_utc first_ms second_ms retries ada cost delta_usdt ex3_usdt recent_usdt",outcomes)
    save_csv(OUT/"paired_trades.csv","market slot_utc planned_utc pair cost delta_usdt",details)


if __name__=="__main__":
    run()
