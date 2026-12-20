"""Reconcile calendar weeks and months directly from settled trade P&L, including idle days."""
import csv
import math
import statistics
from collections import defaultdict
from datetime import date,timedelta
from pathlib import Path

from engine import CAPITAL
from market import utc
from regime_test import FIRST,LAST,SPLIT
from report import save_csv
from spot_archive import DAY

ROOT=Path("reports/daily")
OUT=ROOT/"consistency"
CASES=("strength","original","both","stress")


def read(path):
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def series(trades,first,last):
    totals=defaultdict(list)
    active=set()
    for day,paid,pnl in trades:
        if not (first<=day<last and 0<=paid<math.inf and math.isfinite(pnl)) or (not paid and pnl):
            raise ValueError("Invalid daily ledger")
        totals[day].append(pnl)
        if paid:
            active.add(day)
    cash=CAPITAL
    current=first
    while current<last:
        pnl=math.fsum(totals[current])
        net=pnl/cash
        cash+=pnl
        yield current,current in active,net,cash
        current+=timedelta(days=1)


def periods(days,unit):
    """Whole Monday–Sunday weeks and whole calendar months only."""
    groups=defaultdict(list)
    for day,active,net,cash in days:
        if unit=="week":
            begin=day-timedelta(days=day.weekday())
            stop=begin+timedelta(days=7)
        elif unit=="month":
            begin=day.replace(day=1)
            stop=(begin+timedelta(days=32)).replace(day=1)
        else:
            raise ValueError("Unsupported period")
        groups[begin,stop].append((day,active,net))
    for (begin,stop),rows in sorted(groups.items()):
        if rows[0][0]!=begin or rows[-1][0]!=stop-timedelta(days=1):
            continue
        if len(set(r[0] for r in rows))!=(stop-begin).days or len(rows)!=(stop-begin).days:
            raise ValueError("Unexpected calendar gap")
        yield [begin,stop-timedelta(days=1),sum(r[1] for r in rows),
               sum(r[2]>0 for r in rows),math.prod(1+r[2] for r in rows)-1]


def summarize(periods):
    values=[r[-1] for r in periods]
    wins=sum(r>0 for r in values)
    losses=sum(r<0 for r in values)
    worst=min(periods,key=lambda r:r[-1])
    longest=current=0
    for v in values:
        current=current+1 if v<0 else 0
        longest=max(longest,current)
    return [len(values),wins,losses,len(values)-wins-losses,statistics.median(values),
            worst[0],worst[-1],max(values),longest]


def concentration(days):
    """Set the strongest days to zero without changing later orders or the calendar."""
    ranked=sorted([(math.log1p(net),d) for d,_,net,_ in days],reverse=True)
    wins=[v for v,d in ranked if v>0]
    log_total=math.fsum(v for v,d in ranked)
    counts=(0,1,3,5,10)
    rates=[math.expm1((log_total-math.fsum(wins[:k]))*365.2425/len(days)) for k in counts]
    n=0
    remaining=log_total
    while remaining>1e-14 and n<len(wins):
        remaining-=wins[n]
        n+=1
    return [*rates,n," ".join(str(d) for v,d in ranked[:10] if v>0)]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    first,last,recent=[date.fromisoformat(utc(t)[:10]) for t in (FIRST,LAST,SPLIT)]
    source=ROOT.parent/"strength"
    trades=read(source/"trades.csv")
    plans=read(ROOT/"book-stress/trades.csv")
    baseline={r["market"]:r for r in read(source/"summary.csv")
              if r["basket"]=="main" and r["rule"]=="both" and r["period"]=="full"}
    full={(r["market"],r["rule"]):r for r in read(ROOT/"book-stress/summary.csv") if r["period"]=="full"}
    summaries,log,calendar,stress=[],[],[],[]
    for mode in ("normal","thin"):
        for rule in CASES:
            if rule=="strength":
                ref=baseline[mode]
                ledger=[(date.fromisoformat(r["planned_utc"][:10]),float(r["basis"]),float(r["pnl"]))
                        for r in trades if r["basket"]=="main" and r["rule"]=="both" and r["market"]==mode]
            else:
                ref=full[mode,rule]
                ledger=[(date.fromisoformat(r["planned_utc"][:10]),float(r["paid"]),float(r["pnl"]))
                        for r in plans if r["market"]==mode and r["rule"]==rule]
            days=list(series(ledger,first,last))
            if (not math.isclose(days[-1][3]/CAPITAL-1,float(ref["net"]),abs_tol=1e-9)
                    or len(days)!=(LAST-FIRST)//DAY or sum(r[1] for r in days)!=int(ref.get("active",ref.get("days")))
                    or ("wins" in ref and sum(r[2]>0 for r in days)!=int(ref["wins"]))):
                raise ValueError("Calendar totals disagree with original account")
            calendar.extend([mode,rule,*row] for row in days)
            for label,start in (("full",first),("recent",recent)):
                sub=[r for r in days if r[0]>=start]
                stress.append([mode,rule,label,*concentration(sub)])
                for unit in ("week","month"):
                    results=list(periods(sub,unit))
                    stats=summarize(results)
                    summaries.append([mode,rule,label,unit,*stats])
                    if label=="full":
                        log.extend([mode,rule,unit,*r] for r in results)
                    print(mode,rule,label,unit,*stats[:4],f"{stats[4]:+.3%}",stats[5],f"{stats[6]:+.2%}",stats[-1])
    save_csv(OUT/"summary.csv","market rule period unit periods wins losses flat median worst_start worst best "
             "longest_losing_streak",summaries)
    save_csv(OUT/"periods.csv","market rule unit start end active_days winning_days net",log)
    save_csv(OUT/"calendar.csv","market rule day active gain cash",calendar)
    save_csv(OUT/"concentration.csv","market rule period cagr ex1 ex3 ex5 ex10 break_even_days best_dates",stress)


if __name__=="__main__":
    run()
