"""Reconcile scheduled sales with historical minute execution. No historical L2."""
import csv
import math
from pathlib import Path

from breadth import PERIODS
from exits import Exit, MARKETS, Order
from market import utc
from minute_audit import timestamp
from report import save_csv
from risk_replay import FIELDS, replay
from rotation_data import panel
from rotation_run import load, split
from rsi_split import compare

OUT=Path("reports/staging")
ROTATION=Path("reports/rotation")
BLIND=Path("reports/blind")
MODES={"benchmark":(None,None),"paper":(0,30),"early":(30,30),"adaptive":(0,0)}


def read_orders(path,rule):
    orders,trend={},{}
    with path.open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["rule"]!=rule:
                continue
            t=timestamp(r["planned_utc"])
            batch=orders.setdefault(t,[])
            if any(o.pair==r["pair"] for o in batch) or batch and (t in trend)!=bool(int(r["trend"])):
                raise ValueError("Mixed or duplicate signal")
            batch.append(Order(r["pair"],t,float(r["open"]),float(r["capacity"]),float(r["weight"])))
            if int(r["trend"]):
                trend[t]=Exit("day",hold=1440)
    if not orders:
        raise ValueError("Missing signal plan")
    return dict(sorted(orders.items())),trend


def inputs():
    main=read_orders(ROTATION/"orders.csv","main")
    traded=read_orders(ROTATION/"orders.csv","trades")
    return {"main":main,"fixed_reversal":split(traded,main),
            "blind":read_orders(BLIND/"plan.csv","favor")}


def check(name,rows):
    folder,rule=(BLIND,"favor") if name=="blind" else (ROTATION,name)
    with (folder/"summary.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["rule"]==rule}
    for _,mode,market,period,*values in rows:
        if mode=="benchmark" and any(not math.isclose(x,float(ref[market,period][key]),abs_tol=1e-10)
                                    for key,x in zip(FIELDS.split(),values,strict=True)):
            raise ValueError(f"{name} {market} {period}: reference changed")


def run():
    modes=inputs()
    bars=load(modes,panel(),False)
    results,ledger,paired,years=[],[],[],[]
    for name,(orders,trend) in modes.items():
        book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
        daily={}
        rows=[]
        for mode,(rev,up) in MODES.items():
            override={t:Exit("day",hold=1440,lead=up) for t in trend}
            for market in MARKETS:
                for period,left,right in PERIODS:
                    stats,days,decisions,trades=replay(book,override,"stopped",market,left,right,
                                                      reversal=Exit("time",lead=rev))
                    rows.append([name,mode,market.label,period,*stats])
                    if period=="full":
                        daily["available" if mode=="paper" else mode,market.label]=days
                        ledger.extend([name,mode,market.label,*d,*r[1:]]
                                      for d,r in zip(decisions,trades,strict=True))
                        for y in range(2022,2027):
                            net=math.prod(1+x for d,x in days.items() if d.startswith(str(y)))-1
                            years.append([name,mode,market.label,y,net])
                        if not math.isclose(math.prod(1+y[-1] for y in years[-5:])-1,stats[2],abs_tol=1e-9):
                            raise ValueError("Annual results do not reconcile")
                        print(name,mode,market.label,*(f"{v:+.2%}" for v in stats[3:5]),
                              stats[6],"unfinished",flush=True)
        check(name,rows)
        results.extend(rows)
        paired.extend([name,*r] for r in compare(PERIODS,daily,tuple(k for k in MODES if k!="paper")))
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"summary.csv","basket mode market period "+FIELDS,results)
    save_csv(OUT/"years.csv","basket mode market year net",years)
    save_csv(OUT/"trades.csv","basket mode market planned_utc pair trend weight after_stop entry_utc "
             "last_minute_utc qty buy_vwap basis proceeds reason residual pnl",ledger)
    save_csv(OUT/"paired.csv","basket mode market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",paired)


if __name__=="__main__":
    run()
