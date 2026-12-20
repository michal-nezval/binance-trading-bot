"""Verify the constant-symbol and original ledgers from the raw minute archives."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np
from assets83 import (OUT,SPEC,ASSETS,TICKET,PLAN,DATES,compare,check,read,digest,atomic,lower_priority,
                      parent,stamp,save_csv)
from audit79 import verify,circle,minute,DAY


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    for path,h in result["sources"].items():
        check(digest(Path(path))==h,"Stale code")
    for path,h in result["files"].items():
        check(digest(OUT/path)==h,"Changed results")
    grouped,totals = defaultdict(list),defaultdict(list)
    cash,locked = defaultdict(lambda:PLAN["initial_cash"]),defaultdict(str)
    def key(r):
        return r["arm"],r["choice"],r["scenario"]
    p = parent()
    for r in read("trades.csv",OUT):
        k,t = key(r),r["decision"]
        check(locked[k]<t<r["entry"]<=r["last_attempt"] and t[:10]==r["last_attempt"][:10],"Overlap")
        locked[k] = r["last_attempt"]
        compare(min(TICKET,cash[k]*PLAN["limit"]),r["budget"])
        d = (stamp(t[:10])-int(DATES[0]))//DAY
        x = p[k[0]][d,minute(t)//15]
        check(x.max()>0 and (ASSETS[x.argmax()] if k[1]=="original" else k[1])==r["asset"],"Wrong choice")
        cash[k] += float(r["net"])
        grouped[t[:7],r["asset"]].append(r)
    for (m,a),batch in grouped.items():
        raw = circle(a,m)
        for r in batch:
            totals[key(r)].append(verify(r,raw))
    expected = {(arm,choice,s) for arm in p for choice in ("original",*ASSETS) for s in PLAN["scenarios"]}
    simulations = read("simulation.csv",OUT)
    check(len(simulations)==len(expected) and {key(r) for r in simulations}==expected,"Incomplete simulations")
    for r in simulations:
        k = key(r)
        compare(len(totals[k]),r["trades"])
        compare(cash[k]-PLAN["initial_cash"],r["net"])
        compare(np.array(totals[k])[:,-1].sum(),r["net"])
    trials = read("random.csv",OUT)
    for r in read("comparison.csv",OUT):
        part = [v for v in trials if (v["arm"],v["scenario"])==(r["arm"],r["scenario"])]
        check([int(v["trial"]) for v in part]==list(range(SPEC["draws"])),"Missing trial")
        net = np.array([float(v["net"]) for v in part])
        compare(net.mean(),r["mean"])
        compare((net<float(r["net"])).sum(),r["beaten"])
    info = dict(confirmed=sum(map(len,totals.values())),archives=len(grouped),accounts=len(simulations),
                random_totals=len(trials),result=digest(OUT/"result.json"),code=digest(Path(__file__)))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
