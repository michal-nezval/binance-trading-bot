"""Short public one-second price histories for account 19. Never sends private requests."""
import argparse
import csv

from daily_policy import EVENING,SYMBOLS
from exits import Order
from market import STEP,stamp
from regime_test import FIRST,SPLIT
from seconds import ROOT,download,load
from spot_archive import DAY
from weekly_policy import allowed
from weekly_execution import OUT


def requests():
    seen=set()
    # Preload alternative slots when the book fills an order that the volume
    # model skipped. This is a cache manifest only, never a trading signal.
    with (OUT.parent.parent/"evening-time/ledger.csv").open(encoding="utf-8") as file:
        rows=[r for r in csv.DictReader(file) if r["market"]=="normal" and r["rule"]=="original"]
    for left in (FIRST,SPLIT):
        last=None
        for r in rows:
            day=stamp(r["day"])
            if day<left:
                continue
            if r["extra"]=="1":
                t=day+EVENING+STEP
                if not allowed("reserve")(t,"extra",last):
                    continue
                pair=r["pair"]
                if pair not in {s+"USDT" for s in SYMBOLS} or not "2022-01-01"<=r["day"]<"2026-12-01":
                    raise ValueError("Invalid book window")
                if (pair,t) not in seen:
                    seen.add((pair,t))
                    yield Order(pair,t,0.,0.,0.)
            last=day
    with (OUT/"trades.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["extra"]!="1" or r["rule"]!="reference":
                continue
            pair=r["pair"]
            if pair not in {s+"USDT" for s in SYMBOLS} or not "2022-01-01"<=r["day"]<"2026-12-01":
                raise ValueError("Invalid evening window")
            t=stamp(r["day"])+EVENING+STEP
            if (pair,t) not in seen:
                seen.add((pair,t))
                yield Order(pair,t,0.,0.,0.)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    args=parser.parse_args()
    entries=list(requests())
    missing=[o for o in entries if not (ROOT/f"{o.pair}-{o.time}.json").exists()]
    print(len(entries),"orders",len(missing),"uncached",flush=True)
    if args.download:
        download(missing)
    print(sum(len(load(o)) for o in entries),"valid seconds")
