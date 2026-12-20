"""Reconcile the minute replay to the cash ledger and decompose opening-range trades."""
import csv
import math
from collections import defaultdict
from datetime import datetime,timedelta

from engine import CAPITAL,Costs
from exits import MARKETS
from morning_range import OUT
from report import save_csv


def read(path):
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def audit(trades,summary,decisions,mode):
    costs=Costs(slip=mode.slip)
    days=defaultdict(float)
    morning={}
    previous=None
    for r in trades:
        day=r["day"]
        paid,pnl=float(r["paid"]),float(r["pnl"])
        if not (paid>=0 and math.isfinite(paid+pnl) and paid+pnl>=-1e-8 and float(r["residual"])<1e-10):
            raise ValueError("Invalid cash or residual")
        if paid==0:
            if pnl!=0 or r["reason"]!="skip":
                raise ValueError("Invalid skipped order")
            continue
        start,end=r["entry_utc"],r["last_sale_utc"]
        if start[:10]!=day or end[:10]!=day or end<=start or (previous and start<previous):
            raise ValueError("Invalid ledger timing")
        previous=start
        days[day]+=pnl
        if r["kind"]!="morning":
            continue
        signal=decisions[day]
        at=datetime.fromisoformat(signal["decision_utc"])
        entry=datetime.fromisoformat(start)
        if (day in morning or signal["asset"]+"USDT"!=r["pair"] or
                entry-at!=timedelta(minutes=15+mode.delay)):
            raise ValueError("Duplicated or mistimed range fill")
        gross_buy=paid/costs.buy
        gross_sale=(paid+pnl)/costs.sell
        morning[day]=(gross_buy,gross_sale,pnl)
    if (len(days)!=int(summary["active"]) or sum(p>0 for p in days.values())!=int(summary["wins"]) or
            len(morning)!=int(summary["morning_days"]) or
            sum(v[2]>0 for v in morning.values())!=int(summary["morning_wins"]) or
            not math.isclose(math.fsum(days.values())/CAPITAL,float(summary["net"]),abs_tol=1e-9)):
        raise ValueError("Inconsistent daily or range ledger")
    buy,sale,net=(math.fsum(t[i] for t in morning.values()) for i in range(3))
    gross=sale-buy
    return [len(morning),buy,gross,gross-net,net,gross/(buy+sale) if buy else None]


def run():
    modes={m.label:m for m in MARKETS}
    signals=defaultdict(dict)
    for r in read(OUT/"signals.csv"):
        day=r["decision_utc"][:10]
        if day in signals[r["rule"]]:
            raise ValueError("Duplicate daily selection")
        signals[r["rule"]][day]=r
    rows=[]
    for label,folder in (("target",OUT),("close",OUT/"close")):
        trades=defaultdict(list)
        for r in read(folder/"combined_trades.csv"):
            trades[r["rule"],r["market"]].append(r)
        for s in read(folder/"combined.csv"):
            if s["period"]!="full":
                continue
            rule,market=s["rule"],s["market"]
            values=audit(trades[rule,market],s,signals[rule],modes[market])
            rows.append([label,rule,market,*values])
            if values[0] and market=="normal":
                print(label,rule,values[0],*(round(v,2) for v in values[1:-1]),f"{values[-1]:+.4%}")
    save_csv(OUT/"costs.csv","exit rule market filled turnover gross costs net break_even_per_side",rows)


if __name__=="__main__":
    run()
