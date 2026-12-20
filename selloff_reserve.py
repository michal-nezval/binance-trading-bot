"""Use at most 10% for the extra opportunity. Keep the original day open."""
import csv
import math
from dataclasses import replace

from exits import Order, timestamp
from market import STEP
from regime_minute import archive
from selloff import DAY, evaluate, inputs
from washout import FOLDER


def append_later(early,later):
    """Reserve the initial slot for the day even if a fill fails or closes early."""
    first=early[0][0]
    if len(early)!=1 or first.weight>.10 or any(o.time<=first.time+STEP for o,_ in later):
        raise ValueError("Existing signal already known or excessive early allocation")
    remaining=[(o,b) for o,b in later if o.pair!=first.pair]
    total=math.fsum(o.weight for o,_ in remaining)
    if total>.60+1e-10:
        raise ValueError("Original allocation exceeds cap")
    factor=min(1.,(.60-first.weight)/total) if total else 1.
    return early+[(replace(o,weight=o.weight*factor),b) for o,b in remaining]


def combine(base,used,cache):
    groups={t//DAY*DAY:(t,b) for t,b in base}
    for day,orders in used.items():
        early=[(o,cache[o.pair,o.time]) for o in orders]
        groups[day]=(orders[0].time,append_later(early,groups.get(day,(0,[]))[1]))
    return sorted(groups.values())


def run():
    base,periods,trend,blocked=inputs()
    existing={t//DAY*DAY:t for t,_ in base}
    plans={"original":{}}
    windows={}
    with (FOLDER/"signals.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            t=timestamp(r["planned_utc"])
            day=t//DAY*DAY
            if day in blocked or (day in existing and existing[day]<=t+STEP):
                continue
            o=Order(r["pair"],t,float(r["open"]),float(r["capacity"]),.10)
            plans.setdefault(r["rule"],{})[day]=[o]
            windows[o.pair,t]=o
    cache={(o.pair,o.time):archive(o) for o in sorted(windows.values(),key=lambda o:o.time)}
    folder=FOLDER/"reserve"
    folder.mkdir(exist_ok=True,parents=True)
    evaluate(folder,plans,base,trend,periods,cache,combine=combine)


if __name__=="__main__":
    run()
