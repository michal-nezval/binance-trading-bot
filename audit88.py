"""Reconcile optimal fixed-exit schedules against independent minute ZIP arithmetic."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np
from opportunity88 import OUT,SCENARIOS,outcomes
from universe88 import DAY,stamp,utc,read,minute,check,compare,PLAN,digest,atomic,lower_priority
from intraday40 import circle


def independent(data,start,budget,s):
    delay,fraction,slip = PLAN["scenarios"][s]
    i = start+delay
    c = data[:,3]
    if data[i,7]==0:
        return 0.,-1
    px = data[i,5]/data[i,4]
    paid = min(data[i,7]*fraction*(1+slip)*(1+PLAN["fee"]),budget)
    qty = paid/px/(1+slip)/(1+PLAN["fee"])
    grid = np.arange(start+15,1411,15)
    down = np.diff(c[grid-1])<0
    falls = grid[2:][down[1:]&down[:-1]]
    stops = np.flatnonzero(c[i:1410]<=px*(1-PLAN["stop"]))+i+1
    first = min([1410,*falls[:1],*stops[:1]])+delay
    prices = np.divide(data[first:,5],data[first:,4],out=data[first:,0].copy(),where=data[first:,4]>0)
    available = fraction*(data[first:,5]-data[first:,7])/prices
    filled = np.minimum(qty,np.cumsum(available))
    k = np.searchsorted(filled,qty*(1-1e-12))
    check(k<len(filled),"Unfinished selected trade")
    gross = np.diff(np.r_[0.,filled[:k+1]])@prices[:k+1]
    return gross*(1-slip)*(1-PLAN["fee"])-paid,int(first+k)


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    check(result["code"]==digest(Path("opportunity88.py")),"Stale code")
    for path,h in result["files"].items():
        check(digest(OUT/path)==h,"Changed results")
    outcomes()
    inputs = defaultdict(set)
    orders = read("hindsight.csv",OUT)
    for r in orders:
        inputs[r["decision"][:7],r["asset"]].add((r["decision"],int(r["ticket"]),r["case"]))
    expected = {}
    for (m,a),rows in inputs.items():
        raw = circle(a,m)
        for t,b,scenario in rows:
            offset = (int(t[8:10])-1)*1440
            data = raw[offset:offset+1440]
            conditions = ("normal",) if scenario=="normal" else SCENARIOS
            legs = [independent(data,minute(t),b,s) for s in conditions]
            expected[t,a,b,scenario] = min(v[0] for v in legs),max(v[1] for v in legs)
    locked = defaultdict(lambda:-1)
    def key(r):
        return int(r["ticket"]),r["case"],r["scope"]
    totals = defaultdict(list)
    for r in orders:
        t = r["decision"]
        b,scenario,scope = key(r)
        net,last = expected[t,r["asset"],b,scenario]
        compare(net,r["net"])
        compare(last,r["last_minute"])
        day = stamp(t[:10])
        check(net>0 and locked[key(r)]<day+minute(t)*60000,"Overlap or loss")
        locked[key(r)] = day+last*60000
        totals[key(r)].append(net)
    summaries = read("summary.csv",OUT)
    check(len(summaries)==len(totals)==16,"Missing summary")
    for r in summaries:
        compare(len(totals[key(r)]),r["trades"])
        compare(sum(totals[key(r)]),r["net"])
    info = dict(confirmed=len(orders),unique=len(expected),archives=len(inputs),
                result=digest(OUT/"result.json"),code=digest(Path(__file__)))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
