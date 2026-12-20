"""Verify second-level spot sell turnover under the evening limit on potential fill dates."""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path

from daily_policy import SYMBOLS
from evening_bid import OUT
from exits import Order
from market import get,stamp
from minute_spot import MINUTE
from report import atomic
from seconds import COUNT,decode

ROOT=Path("data/bid-seconds")
START=1185*MINUTE
WINDOW=9*60


def requests():
    selected={}
    with (OUT/"matched.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["rule"]!="far" or r["market"]!="normal" or r["route"]!="passive":
                continue
            t=stamp(r["day"])+START
            pair=r["pair"]
            if (t in selected or not stamp("2022-01-01")<=t<stamp("2026-12-01")
                    or pair not in {a+"USDT" for a in SYMBOLS}):
                raise ValueError("Unexpected second window")
            selected[t]=Order(pair,t,0.,0.,0.)
    if not selected:
        raise ValueError("No potential bids")
    return list(selected.values())


def load(order,online=False):
    start=order.time+2*MINUTE
    path=ROOT/f"{order.pair}-{start}.json"
    cached=path.exists()
    if online and not cached:
        rows=get("klines",symbol=order.pair,interval="1s",limit=WINDOW,
                 startTime=start,endTime=start+WINDOW*1000-1)
    else:
        rows=json.loads(path.read_text(encoding="utf-8"))
    if len(rows)!=WINDOW:
        raise ValueError("Incomplete bid seconds "+path.name)
    ticks=[]
    for i in range(0,WINDOW,COUNT):
        ticks.extend(decode(replace(order,time=start+i*1000),rows[i:i+COUNT]))
    if not cached:
        atomic(path,json.dumps(rows,separators=(",",":")))
    return ticks


def run(online):
    orders=requests()
    ROOT.mkdir(exist_ok=True,parents=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for i in range(0,len(orders),15):
            batch=orders[i:i+15]
            for _ in pool.map(lambda o:load(o,online),batch):
                pass
            print(i+len(batch),len(orders),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    run(p.parse_args().download)
