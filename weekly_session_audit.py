"""Verify session ledgers and distinguish more winning weeks from a better net result."""
from collections import defaultdict
import csv
import math
import statistics
from datetime import datetime

from daily_policy import SLOTS
from engine import CAPITAL
from regime_test import FIRST,SPLIT,LAST
from report import save_csv
from spot_archive import DAY
from weekly_session import OUT,attribution


def key(r):
    return r["market"],r["period"],int(r["slot"]),r["hold"]


def read(name):
    with (OUT/(name+".csv")).open(encoding="utf-8") as file:
        yield from csv.DictReader(file)


def check(summary,ledger,weeks):
    left=FIRST if summary["period"]=="full" else SPLIT
    log=[]
    extra={}
    daily=defaultdict(list)
    for r in ledger:
        paid,pnl=float(r["paid"]),float(r["pnl"])
        entry,sale=map(datetime.fromisoformat,(r["entry"],r["sale"]))
        if (float(r["unsold"])>0 or entry>sale or entry.date()!=sale.date()
                or entry.date().isoformat()!=r["day"]):
            raise ValueError("Invalid daily close")
        daily[r["day"]].append(pnl)
        log.append([r["day"],int(r["extra"]),r["pair"],r["entry"],r["sale"],paid,r["reason"],0.,pnl])
        if r["extra"]=="1" and paid:
            if r["day"] in extra:
                raise ValueError("Duplicate fallback entry")
            extra[r["day"]]=r
    cash=CAPITAL
    growth=1.
    for d,values in sorted(daily.items()):
        if d in extra:
            r=extra[d]
            if float(r["paid"])>cash*.0125+1e-7:
                raise ValueError("Exceeded planned position")
            growth*=1+float(r["pnl"])/cash
        cash+=math.fsum(values)
    cagr=(cash/CAPITAL)**(365.2425*DAY/(LAST-left))-1
    if (not math.isclose(cagr,float(summary["cagr"]),abs_tol=1e-9)
            or not math.isclose(growth-1,float(summary["extra_net"]),abs_tol=1e-9)
            or len(extra)!=int(summary["entries"])):
        raise ValueError("Ledger does not match returns")
    moves={}
    for r,w in zip(attribution(log,left,LAST),weeks,strict=True):
        if (w["monday"]!=r[0] or w["kind"]!=r[1]
                or not math.isclose(r[6],float(w["pnl"]),abs_tol=1e-8)):
            raise ValueError("Weekly result mismatch")
        moves[r[0]]=r[6]>0
    if sum(moves.values())!=int(summary["wins"]) or len(moves)!=int(summary["weeks"]):
        raise ValueError("Wrong weekly count")
    return moves,extra


def distribution(extra):
    changes=sorted(float(r["pnl"])/float(r["paid"]) for r in extra.values())
    wins=[v for v in changes if v>0]
    losses=[v for v in changes if v<0]
    tail=changes[:math.ceil(.05*len(changes))]
    return [len(wins),len(losses),statistics.mean(wins) if wins else 0.,
            statistics.mean(losses) if losses else 0.,statistics.mean(tail),
            math.fsum(wins)/-math.fsum(losses) if losses else None]


def run():
    ledger,weeks=defaultdict(list),defaultdict(list)
    for r in read("trades"):
        ledger[key(r)].append(r)
    for r in read("weeks"):
        weeks[key(r)].append(r)
    expected={(m,p,s,h) for m in ("normal","thin") for p in ("full","recent")
              for s in SLOTS for h in (("four",) if s==78 else ("four","close"))}
    checked={}
    for r in read("summary"):
        k=key(r)
        if k in checked or k not in expected:
            raise ValueError("Unexpected session")
        checked[k]=check(r,ledger[k],weeks[k])
    if checked.keys()!=expected:
        raise ValueError("Missing session")
    rows=[]
    for k,(moves,extra) in checked.items():
        m,p,s,h=k
        base,_=checked[m,p,78,"four"]
        _,short=checked[m,p,s,"four"]
        if base.keys()!=moves.keys():
            raise ValueError("Calendar changed")
        gained=sum(v and not base[d] for d,v in moves.items())
        lost=sum(not v and base[d] for d,v in moves.items())
        common=extra.keys()&short.keys()
        if any((extra[d]["entry"],extra[d]["pair"])!=(short[d]["entry"],short[d]["pair"]) for d in common):
            raise ValueError("Different entry in matched horizon")
        rows.append([*k,gained,lost,len(common),len(extra.keys()^short.keys()),*distribution(extra)])
    save_csv(OUT/"audit.csv","market period slot hold gained lost common unmatched win loss "
             "mean_win mean_loss worst_five profit_factor",rows)
    print("Verified",len(checked),"histories")


if __name__=="__main__":
    run()
