"""Reprice fixed orders using only side-specific volume traded after the delay."""
import json
import math
from pathlib import Path
from functools import lru_cache
import numpy as np

from windows33 import PLAN, OUT, load, ledger, SOURCE
from report import save_csv, atomic
from periodic27 import costs, FEE, digest, utc, stamp, lower_priority
from seconds import reconcile, COUNT
from usdc28 import read


@lru_cache(maxsize=12)
def minutes(a,month):
    return read(a,month)


def checked(a,t):
    ticks = load((a,t))
    start = t+PLAN["delay_seconds"]*1000
    month = utc(start)[:7]
    i = (start-stamp(month+"-01"))//60000
    data = minutes(a,month)[i:i+COUNT//60]
    bars = np.column_stack((data[:,:4],data[:,5],data[:,0],data[:,4],data[:,7]))
    reconcile(ticks,bars)
    return ticks,bars[0,0]


def sweep(ticks,seconds,participation,amount,buy):
    """Spend quote before costs on entry, sell base units on exit."""
    if not (0<participation<=1 and 0<seconds<=len(ticks) and 0<=amount<math.inf):
        raise ValueError("Invalid paper order")
    qty = value = 0.
    first = last = None
    for i,(_,_,_,_,turnover,price,_,aggressive) in enumerate(ticks[:seconds]):
        if not (0<=aggressive<=turnover<math.inf and 0<price<math.inf):
            raise ValueError("Invalid second")
        cap = participation*(aggressive if buy else turnover-aggressive)
        remaining = (amount-value)/price if buy else amount-qty
        take = min(cap/price,remaining)
        if take>0:
            qty += take
            value += take*price
            first = i if first is None else first
            last = i
        if (amount-(value if buy else qty))<=1e-12*amount:
            break
    if (value if buy else qty)>amount*(1+1e-10):
        raise ValueError("Overfill")
    return qty,value,first,last


def price(r,ticks,exits,scenario):
    fraction,slip = PLAN["scenarios"][scenario]
    buy,sell = costs(slip)
    budget = float(r["cost"])
    qty,gross,first,last = sweep(ticks,PLAN["entry_seconds"],fraction,budget/buy,True)
    paid = gross*buy
    sold,value,start,end = sweep(exits,PLAN["sale_seconds"],fraction,qty,False)
    received = value*sell
    remain = qty-sold if qty-sold>qty*1e-10 else 0.
    state = "skip" if not qty else "partial" if paid<budget-1e-7 else "filled"
    return dict(scenario=scenario,asset=r["asset"],entry=utc(int(r["start_ms"])),
        exit=utc(int(r["end_ms"])),reason=r["reason"],budget=budget,state=state,
        paid=paid,qty=qty,received=received,residual=remain,net=received-paid,
        first_buy=first,last_buy=last,first_sale=start,last_sale=end,
        original_net=float(r["net"]),tiny=int(0<gross<10))


def summarize(trades):
    def total(k):
        return math.fsum(r[k] for r in trades)
    return [trades[0]["scenario"],len(trades),*[sum(r["state"]==s for r in trades)
            for s in ("filled","partial","skip")],sum(r["tiny"] for r in trades),
            sum(r["residual"]>0 for r in trades),total("budget"),total("paid"),
            total("received"),total("original_net"),total("net")]


def main():
    lower_priority()
    if PLAN["fee"]!=FEE or PLAN["delay_seconds"]%60:
        raise ValueError("Wrong costs or timing")
    groups = {name:[] for name in PLAN["scenarios"]}
    rows = ledger("USDC")
    for i,r in enumerate(rows):
        entry,op = checked(r["asset"],int(r["start_ms"]))
        sale,cl = checked(r["asset"],int(r["end_ms"]))
        if op!=float(r["entry_px"]) or cl!=float(r["exit_px"]):
            raise ValueError("Entry/exit price mismatch")
        for scenario,tx in groups.items():
            tx.append(price(r,entry,sale,scenario))
        if (i+1)%25==0:
            print("Checked",i+1,flush=True)
    OUT.mkdir(exist_ok=True,parents=True)
    summary = [summarize(group) for group in groups.values()]
    save_csv(OUT/"execution.csv","scenario orders filled partial skipped tiny residual budget paid received original_net net",summary)
    save_csv(OUT/"seconds.csv"," ".join(groups["normal"][0]),[list(r.values()) for g in groups.values() for r in g])
    paths = [SOURCE,Path("plan33.json"),Path("windows33.py"),Path("fills33.py"),Path("seconds.py")]
    atomic(OUT/"execution-inputs.json",json.dumps({str(p):digest(p) for p in paths},indent=2))
    print(summary)


if __name__=="__main__":
    main()
