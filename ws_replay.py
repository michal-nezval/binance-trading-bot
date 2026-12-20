"""Replay account 23 against the first fresh L2 event per exchange second.

Samples were collected for the midnight experiment. Each is a standalone
single-market run. Never open the live simulation's database here.
"""
import csv
import gzip
import math
import sqlite3
from bisect import bisect_left,insort
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from itertools import groupby
from pathlib import Path

from dynamic_archive import path
from market import stamp
from report import save_csv
from ws_paper import Trial,MIN,SELL,BUY,CAPITAL,MAX_IMPACT,DAY

OUT=Path("reports/websocket/replay")
# Freeze the original selection so future midnight experiments cannot change it.
SAMPLES=[
    (("2022-01-01","SOLUSDT"),112),
    (("2022-11-01","SOLUSDT"),220),
    (("2023-01-01","XRPUSDT"),1439),
    (("2023-07-01","SOLUSDT"),1439),
    (("2024-05-01","XRPUSDT"),283),
    (("2024-12-01","DOGEUSDT"),100),
    (("2025-01-01","SOLUSDT"),115),
    (("2025-04-01","SOLUSDT"),1439),
    (("2026-04-01","XRPUSDT"),1439),
]


class Side:
    def __init__(self,sign):
        self.sign=sign
        self.keys=[]
        self.sizes={}
        self.edge=None

    def change(self,price,qty,base):
        key=price*self.sign
        if qty:
            if key not in self.sizes:
                insort(self.keys,key)
            self.sizes[key]=qty
            if base and (self.edge is None or self.edge<key):
                self.edge=key
        elif key in self.sizes:
            del self.sizes[key]
            self.keys.pop(bisect_left(self.keys,key))

    def covered(self):
        return self.edge is not None and len(self.keys)>=100 and self.keys[99]<=self.edge

    def levels(self,mid):
        if not self.covered():
            raise ValueError("Top 100 exceed snapshot coverage")
        depth=0.
        for key in self.keys[:100]:
            price=key*self.sign
            if abs(price/mid-1)>MAX_IMPACT:
                break
            depth+=price*self.sizes[key]
        return [[k*self.sign,self.sizes[k]] for k in self.keys[:5]],depth


def stream(reader,pair,cutoff,*,support=False):
    """Apply absolute sizes, removals and snapshot resets in local receipt order."""
    last_received=last_emitted=seq=0
    bid=ask=None
    snapshot=False
    missing=False
    for (exchange_time,receipt,flag),rows in groupby(reader,key=lambda r:(r[2],r[3],r[4])):
        # The downloaded prefix terminates with one row of the next message.
        if int(receipt)>=cutoff*1000:
            return
        t,received=int(exchange_time)//1000,int(receipt)//1000
        if received<last_received or flag not in ("true","false"):
            raise ValueError("Out-of-order archive or invalid update type")
        last_received=received
        base=flag=="true"
        if base and not snapshot:
            if bid is not None:
                yield dict(type="gap",asset=pair[:-4],t=received)
            bid,ask=Side(-1),Side(1)
        if bid is None:
            raise ValueError("Initial snapshot missing")
        snapshot=base
        for exchange,symbol,_,_,_,side,p,q in rows:
            if exchange!="binance" or symbol!=pair or side not in ("bid","ask"):
                raise ValueError("Unexpected book")
            price,qty=float(p),float(q)
            if not (0<price<math.inf and 0<=qty<math.inf):
                raise ValueError("Invalid book level")
            (bid if side=="bid" else ask).change(price,qty,base)
            seq+=1
        if base or t//1000<=last_emitted//1000 or not -1000<=received-t<=3000:
            continue
        if not bid.covered() or not ask.covered():
            if not missing:
                yield dict(type="gap",asset=pair[:-4],t=received,received=received,
                           reason="Top 100 exceed snapshot coverage")
            missing=True
            continue
        missing=False
        buy,sell=-bid.keys[0],ask.keys[0]
        if buy>=sell:
            raise ValueError("Crossed quotes")
        mid=(buy+sell)/2
        buys,bd=bid.levels(mid)
        sells,ad=ask.levels(mid)
        last_emitted=t
        event=dict(type="book",asset=pair[:-4],t=t,received=received,id=seq,
                   bid=buy,ask=sell,bids=buys,asks=sells,buyers=bd,sellers=ad)
        if support:
            event["support_bids"]=[(-k,bid.sizes[k]) for k in bid.keys[:20]]
        yield event
    raise ValueError("Archive truncated before cutoff")


class Sample(Trial):
    def __init__(self,db,stop,pressure):
        super().__init__(db)
        self.stop=stop
        self.pressure=pressure
        self.ready=self.falls=self.bounces=self.votes=0

    def decide(self,r):
        a,t=r["asset"],r["t"]
        if t>=self.stop and not self.state["pos"] and not self.state["pending"]:
            return
        if self.pressure:
            m=self.metrics.get(a)
            if m:
                self.ready+=1
                if m["fall"]>=.008:
                    self.falls+=1
                    if .0015<=m["bounce"]<=.006 and m["change"]>0:
                        self.bounces+=1
                        if m["sustained"]>=.6:
                            self.votes+=1
        super().decide(r)


def ledger(trial):
    if trial.state["pending"] or trial.state["pos"]:
        raise ValueError("Unsettled order")
    purchase=None
    trades=[]
    gross=proceeds=volume=0.
    for t,asset,action,reason,qty,value,pnl in trial.db.execute(
            f"SELECT t,asset,action,reason,qty,amount,pnl FROM {trial.journal} ORDER BY id"):
        if action=="SIGNAL":
            signal=t
        if action=="BUY":
            if purchase or not 1000<=t-signal<=5000:
                raise ValueError("Invalid purchase")
            purchase=(t,qty,value)
            proceeds=volume=0.
        if action=="EXIT":
            decision=t
        if action=="SELL":
            if not purchase or t-decision<1000:
                raise ValueError("Invalid sale")
            volume+=qty
            proceeds+=value
            if abs(volume-purchase[1])<1e-12:
                cost=purchase[2]
                gross=proceeds/SELL-cost/BUY
                trades.append([asset,signal,purchase[0],decision,t,reason,cost,proceeds,gross,proceeds-cost])
                purchase=None
    s=trial.state
    if (purchase or len(trades)!=s["exits"] or len(trades)>3 or
            abs(math.fsum(r[-1] for r in trades)-(s["cash"]-CAPITAL))>1e-7):
        raise ValueError("Ledger does not reconcile")
    return trades


def replay(job):
    (day,pair),minutes=job
    end=stamp(day)+minutes*MIN
    # Reserve 65 minutes for an exit on short extracts. Full-day windows
    # already have the live 22:55 UTC entry cutoff.
    stop=stamp(day)+DAY-65*MIN if minutes==1439 else end-65*MIN
    with closing(sqlite3.connect(":memory:")) as db,closing(sqlite3.connect(":memory:")) as ref:
        accounts=[Sample(db,stop,True),Sample(ref,stop,False)]
        with gzip.open(path(day,pair,minutes),"rt",encoding="ascii",newline="") as file:
            reader=csv.reader(file)
            next(reader)
            for event in stream(reader,pair,end):
                for trial in accounts:
                    if event["type"]=="gap":
                        trial.gap(event["asset"],event["t"],event.get("reason","Snapshot reset"))
                    else:
                        trial.tick(event,event["received"])
        summary=[]
        fills=[]
        for name,trial in zip(("account23","price_only"),accounts):
            trades=ledger(trial)
            signals=trial.db.execute("SELECT COUNT(*) FROM journal WHERE action='SIGNAL'").fetchone()[0]
            summary.append([day,pair,minutes,name,trial.updates,trial.gaps,signals,len(trades),
                            trial.state["wins"],math.fsum(r[-2] for r in trades),math.fsum(r[-1] for r in trades)])
            fills.extend([day,name,*r] for r in trades)
        a=accounts[0]
        counts=[day,pair,a.ready,a.falls,a.bounces,a.votes]
        print(day,minutes,counts[2:],[(r[7],round(r[-1],3)) for r in summary],flush=True)
        return summary,fills,counts


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(max_workers=3) as pool:
        results=list(pool.map(replay,SAMPLES))
    save_csv(OUT/"summary.csv","day pair minutes rule updates gaps signals trades wins gross_usdt net_usdt",
             [row for summary,_,_ in results for row in summary])
    save_csv(OUT/"trades.csv","day rule asset signal_ms entry_ms exit_signal_ms exit_ms reason cost proceeds gross_usdt net_usdt",
             [row for _,trades,_ in results for row in trades])
    save_csv(OUT/"coverage.csv","day pair ready fall rebound pressure",[counts for _,_,counts in results])


if __name__=="__main__":
    run()
