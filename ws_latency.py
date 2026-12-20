"""Replay account 23 with different minimum delays on exchange and receipt clocks."""
import csv
import json
import math
import sqlite3
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack,closing

from report import save_csv
from ws_basket_replay import merged,packets
from ws_bounce import DAYS,FRESH,MARKETS,MINUTES,Feed
from ws_paper import Trial,DAY
from ws_replay import ledger,OUT

DEST=OUT/"latency"
# Base uses the current exchange-time rule. Others additionally wait after receipt.
DELAYS={"base":(0,0),"receipt":(1000,1000),"buy3":(3000,1000),
        "sell3":(1000,3000),"both3":(3000,3000)}


class Latency(Trial):
    def __init__(self,db,pressure,variant):
        super().__init__(db,paired=True,pressure=pressure)
        self.buy_ms,self.sell_ms=DELAYS[variant]
        self.interruptions=[]
        self.exit_received=None

    def decide(self,r):
        pos,p=self.state["pos"],self.state["pending"]
        t=r["t"]
        if p and p["asset"]==r["asset"] and t//DAY==p["t"]//DAY and t<=p["t"]+5000:
            if t-p["t"]<self.buy_ms or r["received"]-p["received"]<self.buy_ms:
                return
        if pos and pos["asset"]==r["asset"] and pos.get("exit") and self.sell_ms:
            if t-pos["exit"]<self.sell_ms or r["received"]-self.exit_received<self.sell_ms:
                return
        super().decide(r)

    def log(self,t,a,action,reason,detail,*args):
        if action=="EXIT":
            self.exit_received=detail["received"]
        super().log(t,a,action,reason,detail,*args)


def simulate(day):
    rows,orders,events=[],[],[]
    with ExitStack() as stack:
        def db():
            return stack.enter_context(closing(sqlite3.connect(":memory:")))
        trials={(name,variant):Latency(db(),name=="account23",variant)
                for name in ("account23","control") for variant in DELAYS}
        feed=Feed(db(),list(trials.values()))
        last=0
        for r in merged([packets(day,a,MINUTES) for a in MARKETS]):
            now=r.get("received",r["t"])
            if now<last:
                raise ValueError("Receipt order")
            last=now
            if r["type"]=="gap":
                feed.gap(r["asset"],now,r.get("reason","Snapshot reset"))
            else:
                feed.tick(r,now)
        with (OUT/"gates/trades.csv").open(encoding="utf-8-sig",newline="") as src:
            baseline=[r for r in csv.DictReader(src) if r["day"]==day]
        for (name,variant),trial in trials.items():
            key=[day,name,variant]
            trades=ledger(trial)
            if variant=="base":
                group="account23" if name=="account23" else "pressure"
                expected=[list(r.values())[2:12] for r in baseline if r["omitted"]==group]
                if expected!=[list(map(str,t)) for t in trades]:
                    raise ValueError("Baseline changed")
            times={}
            signals=skips=0
            for t,a,k,why,detail in trial.db.execute(
                    f"SELECT t,asset,action,reason,detail FROM {trial.journal} WHERE action!='GAP' ORDER BY id"):
                raw=json.loads(detail)
                if k=="SIGNAL":
                    signals+=1
                    raw=raw["book"]
                if k=="SKIP":
                    skips+=1
                else:
                    times[a,k,t]=raw["received"]
                events.append([*key,t,a,k,why,times.get((a,k,t))])
            if skips+len(trades)!=signals:
                raise ValueError("Unresolved order")
            for row in trades:
                a,s,b,e,x=row[:5]
                sent,entry,exit_signal,sale=[times[a,k,t] for k,t in zip(("SIGNAL","BUY","EXIT","SELL"),row[1:5])]
                orders.append([*key,*row,trial.interruptions.count(b),entry-sent,sale-exit_signal])
            rows.append([*key,signals,skips,len(trades),trial.state["wins"],math.fsum(t[-2] for t in trades),
                         math.fsum(t[-1] for t in trades)])
        print(day,[(r[2],r[5],round(r[-1],3)) for r in rows if r[1]=="account23"],flush=True)
        return rows,orders,events


def run():
    with ProcessPoolExecutor(max_workers=3) as pool:
        data=list(pool.map(simulate,(*FRESH,*DAYS)))
    DEST.mkdir(exist_ok=True,parents=True)
    for i,(name,fields) in enumerate((
            ("days","signals skips trades wins gross_usdt net_usdt"),
            ("trades","asset signal_ms entry_ms exit_signal_ms exit_ms reason cost proceeds gross_usdt net_usdt "
                      "exposure_gaps elapsed_buy elapsed_sell"),
            ("events","exchange_ms asset action reason received_ms"))):
        save_csv(DEST/(name+".csv"),"day account variant "+fields,[row for group in data for row in group[i]])


if __name__=="__main__":
    run()
