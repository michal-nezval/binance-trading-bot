"""Verify market and price-constrained orders directly on full untrimmed day files."""
from collections import defaultdict,Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile
import json
import numpy as np
from limit71 import (OUT,SPEC,ASSETS,DATES,PLAN,MIN,stamp,utc,digest,check,compare,read,atomic,
                     save_csv,lower_priority,original,METHODS)
from tape71 import bars,inventory
from intraday40 import TICKET
from audit62 import minute
from audit67 import take


def verify(job):
    r,requests = job
    lower_priority()
    day,asset = r["day"],r["asset"]
    path = Path(r["path"])
    check(digest(path)==r["sha"],"Digest changed")
    with ZipFile(path) as z,z.open(path.stem+".csv") as stream:
        x = np.loadtxt(stream,delimiter=",",usecols=(1,2,3,4,5),
                       converters={5:lambda flag: int(flag.lower() in ("true",b"true"))})
    x[:,3] -= stamp(day)*1000
    prior,raw = bars(asset,day)
    close = raw[:,3]
    verified = Counter()
    rows = []
    for (m,s),start,budget,row in requests:
        delay,share,slip = PLAN["scenarios"][s]
        fee = PLAN["fee"]
        first = start+delay
        until = start+15 if m=="limit" else first+1
        threshold = (close[start-1] if start else prior)*(1-SPEC["discount"])
        lo,hi = np.searchsorted(x[:,3],[first*MIN,until*MIN])
        a = x[lo:hi]
        if m=="limit":
            a = a[(a[:,4]==1)&(a[:,0]<threshold*(1-1e-12))]
            cost = a[:,1]*threshold
        else:
            a = a[a[:,4]==0]
            cost = a[:,2]
        if row is None:
            check(not len(a),"Unrecorded purchase")
            verified["missed"]+=1
            continue
        check(len(a)>0,"Spurious fill")
        ceiling = budget/(1+slip)/(1+fee)
        used = np.minimum(ceiling,share*cost.cumsum())
        k = min(len(used)-1,np.searchsorted(used,ceiling))
        spent = used[k]
        qty = np.sum(np.diff(np.r_[0.,used[:k+1]])*a[:k+1,1]/cost[:k+1])
        price = spent/qty
        paid = spent*(1+fee)*(1+slip)
        compare(row["first_us"],a[0,3])
        compare(row["last_us"],a[k,3])
        compare(minute(row["entry"]),a[0,3]//MIN)
        end = PLAN["last_sell_decision"]*15
        grid = np.arange(start+15,end+1,15)
        c = close[grid-1]
        risks = grid[c<=price*(1-PLAN["stop"])]
        lower = np.diff(c)<0
        falls = grid[2:][lower[1:]&lower[:-1]]
        when,_,why = min([(end,2,"close")]+[(v,0,"risk") for v in risks[:1]]+[(v,1,"decline") for v in falls[:1]])
        sale = int(when)+delay
        check(row["reason"]==why,"Different exit")
        compare(sale,row["sale_minute"])
        sold,value,_,finish = take(x[:,1:],sale,1440,1,qty,share)
        compare(minute(row["last_attempt"]),sale+int(finish//60))
        fees = fee*(spent*(1+slip)+value*(1-slip))
        friction = slip*(spent+value)
        net = value-spent-fees-friction
        for field,v in dict(budget=budget,threshold=threshold,entry_px=price,cost=paid,qty=qty,
                            residual=qty-sold,proceeds_before_costs=value,net=net).items():
            compare(row[field],v)
        rows.append((m,s,paid,value-spent,fees,friction,net))
        verified["confirmed"]+=1
    return verified,rows


def schedule(p,summary,trades):
    orders = {r["decision"]:r for r in trades}
    compare(summary["trades"],len(orders))
    k = summary["method"],summary["scenario"]
    halt = summary["halt"].split(" ",1)[-1]
    cash,locked,missed = PLAN["initial_cash"],"",0
    for d,i in np.argwhere(p.max(2)>0):
        start = int(i)*15
        now = utc(int(DATES[d])+start*60000)
        if now<=locked or (halt and now>halt):
            continue
        asset = ASSETS[p[d,i].argmax()]
        r = orders.pop(now,None)
        yield (now[:10],asset),(k,start,min(TICKET,cash*PLAN["limit"]),r)
        if r is None:
            missed += 1
            continue
        check(r["asset"]==asset and r["last_attempt"][:10]==now[:10],"Wrong asset or day")
        compare(r["forecast_bp"],p[d,i].max())
        locked = r["last_attempt"]
        cash += float(r["net"])
    compare(missed,summary["missed"])
    compare(cash-PLAN["initial_cash"],summary["net"])
    check(not orders,"Unplanned orders")


def main():
    lower_priority()
    record = json.loads((OUT/"result.json").read_text())
    for name,h in record["sources"].items():
        check(digest(Path(name))==h,"Stale code")
    for name,h in record["files"].items():
        check(digest(OUT/name)==h,"Changed results")
    p = original()
    requests,orders,costs = defaultdict(list),defaultdict(list),defaultdict(list)
    for r in read("trades.csv",OUT):
        orders[r["method"],r["scenario"]].append(r)
    accounts = read("simulation.csv",OUT)
    keys = {(m,s) for m in METHODS for s in PLAN["scenarios"]}
    check({(r["method"],r["scenario"]) for r in accounts}==keys==set(orders) and len(accounts)==len(keys),"Missing controls")
    for summary in accounts:
        k = summary["method"],summary["scenario"]
        for pair,req in schedule(p,summary,orders[k]):
            requests[pair].append(req)
    index = {(r["day"],r["asset"]):r for r in inventory(p)}
    jobs = [(index[k],batch) for k,batch in requests.items()]
    totals = Counter()
    with ProcessPoolExecutor(max_workers=3) as pool:
        for counts,rows in pool.map(verify,jobs):
            totals.update(counts)
            for m,s,*amounts in rows:
                costs[m,s].append(amounts)
    check(totals["confirmed"]==sum(map(len,orders.values())),"Missing orders")
    save_csv(OUT/"costs.csv","method scenario trades paid gross fees slippage net",
             [[*k,len(rows),*np.sum(rows,axis=0)] for k,rows in sorted(costs.items())])
    info = dict(**totals,archives=len(jobs),code=digest(Path(__file__)),results=digest(OUT/"result.json"))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
