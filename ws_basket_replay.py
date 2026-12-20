"""Merge simultaneous L2 samples in receipt order. Replay one shared cash balance."""
import csv
import gzip
import heapq
import math
import sqlite3
from contextlib import closing

from dynamic_archive import path
from market import stamp
from report import save_csv
from spot_archive import ASSETS
from ws_replay import OUT,MIN,Sample,ledger,stream

DATE="2026-12-01"
SPAN=180


def packets(day,asset,minutes,*,support=False):
    pair=asset+"USDT"
    with gzip.open(path(day,pair,minutes),"rt",encoding="ascii",newline="") as file:
        reader=csv.reader(file)
        next(reader)
        yield from stream(reader,pair,stamp(day)+minutes*MIN,support=support)


def merged(feeds):
    # Equal receive times keep the fixed ASSETS tie order.
    return heapq.merge(*feeds,key=lambda e:e.get("received",e["t"]))


def run(day=DATE,minutes=SPAN):
    start=stamp(day)
    if not 80<minutes<=1440:
        raise ValueError("Insufficient time to open and settle")
    stop=start+(minutes-65)*MIN
    counts={a:[0,0,0,0,0,0] for a in ASSETS}
    last=start
    summary,orders=[],[]
    with closing(sqlite3.connect(":memory:")) as db,closing(sqlite3.connect(":memory:")) as ref:
        trials=[Sample(db,stop,True),Sample(ref,stop,False)]
        for r in merged([packets(day,a,minutes) for a in ASSETS]):
            t=r.get("received",r["t"])
            if t<last:
                raise ValueError("Market time reversed")
            last=t
            c=counts[r["asset"]]
            if r["type"]=="gap":
                for trial in trials:
                    trial.gap(r["asset"],t,r.get("reason","Snapshot reset"))
                c[1]+=1
                continue
            c[0]+=1
            a=trials[0]
            before=[a.ready,a.falls,a.bounces,a.votes]
            for trial in trials:
                trial.tick(r,t)
            for j,(prev,curr) in enumerate(zip(before,[a.ready,a.falls,a.bounces,a.votes])):
                c[j+2]+=curr-prev
        if not all(row[0] for row in counts.values()):
            raise ValueError("Missing symbol")
        for label,trial in zip(("account23","price_only"),trials):
            fills=ledger(trial)
            signals=trial.db.execute("SELECT COUNT(*) FROM journal WHERE action='SIGNAL'").fetchone()[0]
            summary.append([day,minutes,label,trial.updates,trial.gaps,signals,len(fills),trial.state["wins"],
                            math.fsum(r[-2] for r in fills),math.fsum(r[-1] for r in fills)])
            orders.extend([day,label,*r] for r in fills)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"basket.csv","day minutes rule updates gaps signals trades wins gross_usdt net_usdt",summary)
    save_csv(OUT/"basket-trades.csv","day rule asset signal_ms entry_ms exit_signal_ms exit_ms reason cost proceeds gross_usdt net_usdt",orders)
    save_csv(OUT/"basket-coverage.csv","day asset samples coverage_gaps ready fall rebound pressure",
             [[day,a,*r] for a,r in counts.items()])
    print(summary)
    print(counts)


if __name__=="__main__":
    run()
