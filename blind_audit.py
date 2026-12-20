"""Reconcile the frozen experiments and isolate budget, costs and signal contributions."""
import csv
import math
from itertools import groupby
from pathlib import Path
from statistics import median

from blind import OUT
from engine import CAPITAL, Costs
from report import save_csv

REFERENCE=Path("reports/shape/main/focus")


def read(path):
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def reconcile(rows,expected):
    """Mark each trading day from opening cash. Never compound individual simultaneous trades."""
    cash=CAPITAL
    log=[]
    prev=None
    costs=Costs()
    for day,items in groupby(rows,lambda r:r["planned_utc"][:10]):
        if prev is not None and day<=prev:
            raise ValueError("Unsorted trades")
        prev=day
        pnl=0.
        used=0.
        pairs=set()
        for r in items:
            name=r["pair"]
            if name in pairs:
                raise ValueError("Duplicate position")
            pairs.add(name)
            weight=float(r["after_stop"])
            paid,gain=float(r["basis"]),float(r["pnl"])
            received=paid+gain
            if (not -1e-8<=paid<=cash*weight+1e-8 or received< -1e-8
                    or not math.isclose(float(r.get("proceeds",received)),received,abs_tol=1e-8)):
                raise ValueError("Trade ledger inconsistent")
            friction=paid-paid/costs.buy+received/costs.sell-received
            used+=paid
            pnl+=gain
            log.append((name,r["trend"],cash*weight,paid,gain,friction,int(r["reason"]=="stop")))
        if used>cash*.6+1e-8:
            raise ValueError("Overspent opening cash")
        cash+=pnl
    if not math.isclose(cash,CAPITAL*(1+expected),abs_tol=1e-6):
        raise ValueError("Mismatch in final cash")
    return log


def totals(rows):
    budget=math.fsum(r[2] for r in rows)
    spent=math.fsum(r[3] for r in rows)
    net=math.fsum(r[4] for r in rows)
    cost=math.fsum(r[5] for r in rows)
    return [len(rows),sum(r[3]>0 for r in rows),sum(r[6] for r in rows),budget,spent,
            spent/budget if budget else 0.,median(r[3] for r in rows),net,cost,net+cost,
            net/spent if spent else 0.]


def run():
    summary=[]
    for panel,folder,path in (("main",REFERENCE,"minute.csv"),("blind",OUT,"summary.csv")):
        runs=read(folder/path)
        trades=read(folder/"trades.csv")
        for rule in ("weekly","favor"):
            expected=next(float(r["net"]) for r in runs if r["rule"]==rule
                          and r["market"]=="normal" and r["period"]=="full")
            log=reconcile([r for r in trades if r["rule"]==rule and r.get("market","normal")=="normal"],expected)
            for label,group in [("all",log),("trend",[r for r in log if r[1]=="1"]),
                                ("reversal",[r for r in log if r[1]=="0"])]:
                stats=totals(group)
                summary.append([panel,rule,label,*stats])
                print(panel,rule,label,stats[1],f"used {stats[5]:.1%} PnL {stats[7]:.2f} cost {stats[8]:.2f}")
            for pair in sorted({r[0] for r in log}):
                summary.append([panel,rule,pair,*totals([r for r in log if r[0]==pair])])
    save_csv(OUT/"attribution.csv","panel rule subset signals filled stops nominal_budget spent fraction "
             "median_basis pnl modeled_cost gross_same_qty pnl_per_spent",summary)


if __name__=="__main__":
    run()
