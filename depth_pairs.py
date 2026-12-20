"""Pair simultaneous book observations. Keep the historical preview separate from live labels."""
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path

from depth_preview import OUT
from depth_study import HORIZONS,LAG,TOLERANCE,MINUTE
from market import utc
from report import save_csv
from spot_archive import ASSETS,DAY


def compare(rows):
    slots=defaultdict(dict)
    clocks=defaultdict(set)
    for r in rows:
        key=int(r["slot"]),int(r["horizon"])
        asset=r["asset"]
        if asset not in ASSETS or asset in slots[key] or key[1] not in HORIZONS:
            raise ValueError("Invalid asset, horizon or duplicate entry")
        if r["state"]!="done":
            slots[key][asset]=None
            continue
        start,entry,end=(int(r[k]) for k in ("observed","entry","finished"))
        if not (key[0]<=start<=key[0]+TOLERANCE and LAG<=entry-start<=TOLERANCE
                and 0<=end-entry-key[1]*MINUTE<=TOLERANCE and start//DAY==end//DAY
                and int(r["seq"])<int(r["entry_id"])<int(r["exit_id"])):
            raise ValueError("Invalid settlement timing")
        clocks[key].add((start,entry,end))
        gain=float(r["gain"])
        if not math.isclose(float(r["proceeds"])/float(r["paid"])-1,gain,abs_tol=1e-10):
            raise ValueError("Bad return")
        slots[key][asset]=r["bucket"],gain
    results=[]
    for (t,h),group in sorted(slots.items()):
        # Compare only when no coin is missing. This estimates the liquid part of the market.
        if len(group)!=len(ASSETS) or None in group.values() or len(clocks[t,h])!=1:
            continue
        for side in ("buyers","sellers"):
            chosen=[gain for kind,gain in group.values() if kind==side]
            remaining=[gain for kind,gain in group.values() if kind!=side]
            if chosen and remaining:
                lhs=statistics.mean(chosen)
                rhs=statistics.mean(remaining)
                results.append([utc(t),h,side,len(chosen),lhs,rhs,lhs-rhs])
    return results


def run(folder):
    with (folder/"depth-study.csv").open(encoding="utf-8") as file:
        results=compare(csv.DictReader(file))
    save_csv(folder/"depth-pairs.csv","slot_utc horizon group selected group_mean others_mean difference",results)
    print(folder)
    for h in HORIZONS:
        for side in ("buyers","sellers"):
            sample=[r for r in results if r[1]==h and r[2]==side]
            if sample:
                print(h,side,len(sample),*(f"{statistics.mean(r[k] for r in sample):+.3%}" for k in (4,5,6)))


if __name__=="__main__":
    for path in (OUT,Path("reports/reversal")):
        if (path/"depth-study.csv").exists():
            run(path)
