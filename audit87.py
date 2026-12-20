"""Reconcile each size's cash and fills to the exchange files and recheck all rolling totals."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from math import fsum
from sizing87 import (OUT,BASE,CASH,SPEC,TICKETS,DATES,ASSETS,PLAN,read,utc,parent,json,digest,atomic,lower_priority,
                      check,compare,np)
from audit81 import verify


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    for path,h in result["sources"].items():
        check(digest(Path(path))==h,"Stale code")
    for path,h in result["files"].items():
        check(digest(OUT/path)==h,"Changed results")
    p = parent()["single"]
    proposals = [(utc(int(DATES[d]+i*900000)),ASSETS[a]) for d,i,a in np.argwhere(p>0)]
    source = {(r["day"],r["asset"]):r for r in read("archives.csv",BASE)}
    grouped,orders,days,ceiling = (defaultdict(list) for _ in range(4))
    def key(r):
        return r["mode"],int(r["ticket"]),r["scenario"]
    for r in read("trades.csv",OUT):
        orders[key(r)].append(r)
    for r in read("days.csv",OUT):
        days[key(r)].append(r)
    for r in read("bound.csv",OUT):
        ceiling[int(r["ticket"]),r["method"]].append(r)
    def calendar(row,items,field):
        check([v["day"] for v in items]==[utc(int(d))[:10] for d in DATES],"Wrong calendar")
        daily = [float(v[field]) for v in items]
        totals = [sum(daily[i:i+365]) for i in range(len(daily)-364)]
        compare(min(totals),row["min365"])
        compare(max(totals),row["max365"])
        return fsum(daily)
    for r in read("rolling.csv",OUT):
        compare(calendar(r,ceiling[int(r["ticket"]),r["method"]],"upper"),r["full"])
    rows = read("simulation.csv",OUT)
    expected = {(m,t,s) for m in ("guard","stress") for t in SPEC["tickets"] for s in PLAN["scenarios"]}
    check({key(r) for r in rows}==expected and len(rows)==len(expected),"Missing results")
    for r in rows:
        k = key(r)
        total,lock = float(CASH),""
        compare(calendar(r,days[k],"net"),r["net"])
        compare(fsum(float(v["ex3"]) for v in days[k]),r["ex3"])
        actual = orders[k]
        compare(len(actual),r["trades"])
        check(int(r["missed"])==0,"Review missed entries")
        for at,asset in proposals:
            if at<=lock:
                continue
            if not actual and r["halt"]:
                break
            order = actual.pop(0)
            check(at==order["decision"] and order["asset"]==asset,"Asset mismatch")
            compare(min(k[1],total*k[1]/CASH),order["budget"])
            total += float(order["net"])
            lock = order["last_attempt"]
            grouped[at[:10],asset].append(dict(order,arm=k[:2]))
        check(not actual,"Extra entry")
        compare(total-CASH,r["net"])
    costs = defaultdict(list)
    with ProcessPoolExecutor(max_workers=3) as pool:
        for batch in pool.map(verify,[(source[k],v) for k,v in grouped.items()]):
            for arm,s,*amounts in batch:
                costs[(*arm,s)].append(amounts)
    for r in rows:
        for name,value in zip(("gross","fees","slippage","net"),np.sum(costs[key(r)],axis=0),strict=True):
            compare(value,r[name])
    info = dict(confirmed=sum(map(len,costs.values())),archives=len(grouped),accounts=len(rows),
                result=digest(OUT/"result.json"),code=digest(Path(__file__)),verifier=digest(Path("audit81.py")))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
