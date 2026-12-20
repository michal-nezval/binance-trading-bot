"""Public, read-only Binance Spot samples for fixed account 31 trade attribution."""
import csv
import sys
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import market
import seconds
from report import atomic
from spot_archive import ASSETS

PLAN = json.loads(Path("plan33.json").read_text())
START,END = map(market.stamp,PLAN["period"])
ROOT = Path("data/windows33")
OUT = Path("reports/attribution33")
SOURCE = Path("reports/adjust31/exits.csv")


def ledger(quote):
    with SOURCE.open() as f:
        rows = [r for r in csv.DictReader(f) if r["quote"]==quote and r["scenario"]=="normal"]
    previous = START-market.STEP
    for r in rows:
        t,end = int(r["start_ms"]),int(r["end_ms"])
        if (r["asset"] not in ASSETS or not START<=t<end<END or t<=previous or
                t%market.STEP or end%market.STEP or float(r["cost"])<=0):
            raise ValueError("Invalid closed ledger")
        previous = end
    if not rows:
        raise ValueError("No trades")
    return rows


def load(key,download=False):
    a,t = key
    if not START<=t<END or t%market.STEP or a not in ASSETS or PLAN["quote"]!="USDC":
        raise ValueError("Invalid public window")
    start = t+PLAN["delay_seconds"]*1000
    order = SimpleNamespace(pair=a+"USDC",time=start)
    path = ROOT/f"{order.pair}-{start}.json"
    if download and not path.exists():
        raw = market.get("klines",symbol=order.pair,interval="1s",limit=seconds.COUNT,
                         startTime=start,endTime=start+seconds.COUNT*1000-1)
        seconds.decode(order,raw)
        atomic(path,json.dumps(raw,separators=(",",":")))
    return seconds.decode(order,json.loads(path.read_text()))


def main(download):
    ROOT.mkdir(exist_ok=True,parents=True)
    jobs = [(r["asset"],int(r[k])) for r in ledger("USDC") for k in ("start_ms","end_ms")]
    with ThreadPoolExecutor(3) as pool:
        for i in range(0,len(jobs),9):
            list(pool.map(lambda job:load(job,download),jobs[i:i+9]))
            print(min(i+9,len(jobs)),len(jobs),flush=True)


if __name__=="__main__":
    main(sys.argv[1:]==["--download"])
