"""Verify second-level public candles, then replay fixed orders against them."""
from concurrent.futures import ThreadPoolExecutor
import csv
from collections import defaultdict
import json
from pathlib import Path
from hashlib import sha256

from exits import Order,MARKETS
import market
import seconds
from transfer28 import PLAN,OUT,HEADER,LEFT,RIGHT,CAP,capped,bars,evaluate,atomic,save_csv,ASSETS
from usdc28 import ROOT

CACHE = ROOT/"seconds"


def load(o,download=False):
    if o.pair not in {a+"USDC" for a in ASSETS} or not LEFT<=o.time<RIGHT or o.time%market.STEP:
        raise ValueError("Invalid USDC order")
    path = CACHE/f"{o.pair}-{o.time}.json"
    if not path.exists() and download:
        raw = market.get("klines",symbol=o.pair,interval="1s",limit=seconds.COUNT,
                         startTime=o.time,endTime=o.time+seconds.COUNT*1000-1)
        seconds.decode(o,raw)
        atomic(path,json.dumps(raw,separators=(",",":")))
    return seconds.decode(o,json.loads(path.read_text()))


def run(quote,download):
    orders = defaultdict(list)
    trend = set()
    with (OUT/f"{quote}-orders.csv").open() as f:
        for r in csv.DictReader(f):
            if r["rule"]!=PLAN["rule"]:
                continue
            t = int(r["ms"])
            o = Order(r["pair"],t,*[float(r[k]) for k in ("open","capacity","weight")])
            if not o.pair.endswith(quote) or market.utc(t)!=r["planned_utc"]:
                raise ValueError("Invalid order")
            orders[t].append(o)
            if int(r["trend"]):
                trend.add(t)
    if quote=="USDC" and download:
        CACHE.mkdir(parents=True,exist_ok=True)
        jobs = [o for group in orders.values() for o in group]
        with ThreadPoolExecutor(3) as pool:
            for i in range(0,len(jobs),9):
                list(pool.map(lambda o:load(o,True),jobs[i:i+9]))
                print("Verified",min(i+9,len(jobs)),len(jobs),flush=True)
    ledger,summary,book,refs = [],[],[],{}
    for t,batch in sorted(orders.items()):
        group = []
        for o in capped(batch,CAP):
            minutes = bars(o)
            ticks = seconds.load(o) if quote=="USDT" else load(o)
            seconds.reconcile(ticks,minutes)
            group.append((o,minutes,ticks))
            refs[f"{t}-{o.pair}"] = sha256(repr(ticks).encode()).hexdigest()
        book.append((t,group))
    for scenario in MARKETS:
        if scenario.label not in PLAN["second_scenarios"]:
            continue
        key = [quote,PLAN["rule"],"matched",scenario.label]
        row,log = evaluate(book,trend,scenario,second=True)
        if quote=="USDT" and abs(row[2]-{"normal":60.561,"thin":37.612}[scenario.label])>.01:
            raise ValueError("Historical second replay changed")
        ledger.extend([[*key,*r] for r in log])
        summary.append([*key,*row])
        print(*key,*row,flush=True)
    save_csv(OUT/f"{quote}-second.csv",HEADER,summary)
    save_csv(OUT/f"{quote}-second-trades.csv","quote rule sizing market planned_utc pair trend budget first last exit_sec avg qty cost received reason residual net",ledger)
    atomic(OUT/f"{quote}-second-inputs.json",json.dumps(dict(data=refs,plan=PLAN,
           sources={p:sha256(Path(p).read_bytes()).hexdigest() for p in
                    ("transfer28_seconds.py","transfer28.py","seconds.py","second_replay.py")}),indent=2))


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("quote",choices=("USDT","USDC"))
    parser.add_argument("--download",action="store_true")
    args = parser.parse_args()
    run(args.quote,args.download)
