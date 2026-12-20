"""Rebuild passive strategy returns by UTC purchase date and check exposure."""
import csv
import math
from collections import defaultdict
from statistics import mean

from daily_policy import EVENING_WEIGHT
from engine import CAPITAL
from report import save_csv
from resting_run import OUT


def audit(records):
    days=defaultdict(list)
    for r in records:
        day=r["entry_utc"][:10]
        if r["last_sale_utc"][:10]!=day or r["last_sale_utc"]<r["entry_utc"]:
            raise ValueError("Invalid intraday ledger")
        if not math.isclose(float(r["paid"])+float(r["pnl"]),float(r["received"]),abs_tol=1e-8):
            raise ValueError("Inconsistent daily settlement")
        days[day].append(r)
    gains,losses=[],[]
    shared=[]
    alone=[]
    cash=CAPITAL
    for day,entries in sorted(days.items()):
        if len(entries)!=len({r["asset"] for r in entries}) or len(entries)>4:
            raise ValueError("Duplicate or excessive daily exposure")
        if any(not 0<float(r["paid"])<=cash*EVENING_WEIGHT+1e-7 for r in entries):
            raise ValueError("Oversized fill")
        pnl=math.fsum(float(r["pnl"]) for r in entries)
        if pnl!=0:
            (gains if pnl>0 else losses).append(pnl/cash)
        (shared if len(entries)>1 else alone).append(pnl)
        cash+=pnl
    return [len(days),len(gains),len(losses),cash/CAPITAL-1,
            mean(gains) if gains else 0.,mean(losses) if losses else 0.,
            math.fsum(alone),math.fsum(shared),len(shared)]


def run():
    rows=[]
    for name in ("scan","relative","short"):
        fields=["discount","target","mode","market"]
        if name!="scan":
            fields.insert(0,"relative")
        if name=="short":
            fields.append("hold")
        def key(r):
            return tuple(r[k] for k in fields)
        with (OUT/(name+".csv")).open(encoding="utf-8") as file:
            ref={key(r):r for r in csv.DictReader(file) if r["period"]=="full"}
        ledger=defaultdict(list)
        with (OUT/(name+"_trades.csv")).open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                ledger[key(r)].append(r)
        if ledger.keys()!=ref.keys():
            raise ValueError("Missing or unexpected strategies")
        for group,trades in ledger.items():
            stats=audit(trades)
            if any(not math.isclose(v,float(ref[group][k]),abs_tol=1e-9)
                   for k,v in zip(("active","wins","losses","net"),stats[:4])):
                raise ValueError("Mismatched portfolio totals")
            params=("",*group) if name=="scan" else group
            rows.append([name,*(params if name=="short" else (*params,"")),*stats])
        print(name,len(ledger),"ledgers reconciled")
    save_csv(OUT/"audit.csv","scan relative discount target mode market hold active wins losses net mean_win "
             "mean_loss single_usdt multiple_usdt multiple_days",rows)


if __name__=="__main__":
    run()
