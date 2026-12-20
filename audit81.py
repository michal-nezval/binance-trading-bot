"""Reconcile signal availability and fills against all full raw files used for orders."""
from collections import defaultdict,deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile
import json
import numpy as np
from prints81 import (OUT,PLAN,ARMS,TICKET,ASSETS,DATES,MIN,stamp,utc,digest,check,compare,read,atomic,
                      save_csv,lower_priority,minute,signals,inventory)
from audit67 import take
from tape71 import bars


def verify(job):
    source,batch = job
    lower_priority()
    path = Path(source["path"])
    check(digest(path)==source["sha"],"Bad source")
    _,raw = bars(source["asset"],source["day"])
    with ZipFile(path) as z,z.open(path.stem+".csv") as stream:
        x = np.loadtxt(stream,delimiter=",",usecols=(2,3,4,5),
                       converters={5:lambda flag: int(flag.lower() in ("true",b"true"))})
    x[:,2] -= stamp(source["day"])*1000
    costs = []
    for r in batch:
        start = minute(r["decision"])
        delay,share,slip = PLAN["scenarios"][r["scenario"]]
        fee = PLAN["fee"]
        first = start+delay
        compare(minute(r["entry"]),first)
        spent,qty,begin,done = take(x,first,first+1,0,float(r["budget"])/(1+slip)/(1+fee),share)
        compare(qty,r["qty"])
        compare(spent/qty,r["entry_px"])
        compare(spent*(1+fee)*(1+slip),r["cost"])
        close = raw[:,3]
        end = PLAN["last_sell_decision"]*15
        risk = np.flatnonzero(close[first:end]<=spent/qty*(1-PLAN["stop"]))+first+1
        grid = np.arange(start+15,end+1,15)
        lower = np.diff(close[grid-1])<0
        falls = grid[2:][lower[1:]&lower[:-1]]
        when,_,reason = min([(end,2,"close")]+[(v,0,"risk") for v in risk[:1]]+[(v,1,"decline") for v in falls[:1]])
        check(reason==r["reason"],"Wrong trigger")
        sale = int(when)+delay
        compare(sale,r["sale_minute"])
        sold,value,opening,finish = take(x,sale,1440,1,qty,share)
        compare(minute(r["last_attempt"]),sale+int(finish//60))
        compare(qty-sold,r["residual"])
        compare(value,r["proceeds_before_costs"])
        for field,v,clock in (("buy_first_us",begin,first),("buy_last_us",done,first),
                              ("sell_first_us",opening,sale),("sell_last_us",finish,sale)):
            check(int(r[field])==round(v*1e6)+clock*MIN,"Fill timestamp mismatch")
        gross = value-spent
        fees = fee*(spent*(1+slip)+value*(1-slip))
        friction = slip*(spent+value)
        compare(gross-fees-friction,r["net"])
        costs.append((r["arm"],r["scenario"],gross,fees,friction,float(r["net"])))
    return costs


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    for f,h in result["sources"].items():
        check(digest(Path(f))==h,"Stale code")
    for f,h in result["files"].items():
        check(digest(OUT/f)==h,"Changed results")
    p = signals()
    files = {(r["day"],r["asset"]):r for r in inventory(p)}
    grouped,orders,values = defaultdict(list),defaultdict(deque),defaultdict(list)
    for r in read("trades.csv",OUT):
        orders[r["arm"],r["scenario"]].append(r)
    summaries = read("simulation.csv",OUT)
    expected = {(arm,s) for arm in ARMS for s in PLAN["scenarios"]}
    check({(r["arm"],r["scenario"]) for r in summaries}==expected and len(summaries)==len(expected),"Missing scenarios")
    for r in summaries:
        arm,s = r["arm"],r["scenario"]
        k = arm,s
        compare(len(orders[k]),r["trades"])
        cash,lock = PLAN["initial_cash"],""
        compare(r["missed"],0)
        check(not r["halt"],"Review halted account")
        for d,i,a in np.argwhere(p[arm]>0):
            decision = utc(int(DATES[d])+int(i)*900000)
            if decision<=lock:
                continue
            row = orders[k].popleft()
            check(row["decision"]==decision and row["asset"]==ASSETS[a],"Different choice")
            check(decision<row["entry"]<=row["last_attempt"] and decision[:10]==row["last_attempt"][:10],"Clock error")
            compare(row["forecast_bp"],p[arm][d,i,a])
            compare(min(TICKET,cash*PLAN["limit"]),row["budget"])
            grouped[decision[:10],row["asset"]].append(row)
            lock = row["last_attempt"]
            cash += float(row["net"])
        check(not orders[k],"Extra trade")
        compare(cash-PLAN["initial_cash"],r["net"])
    with ProcessPoolExecutor(max_workers=3) as pool:
        for batch in pool.map(verify,[(files[k],part) for k,part in grouped.items()]):
            for arm,s,*amounts in batch:
                values[arm,s].append(amounts)
    rows = []
    for r in summaries:
        k = r["arm"],r["scenario"]
        compare(len(values[k]),r["trades"])
        costs = np.sum(values[k],axis=0)
        compare(costs[-1],r["net"])
        rows.append([*k,len(values[k]),*costs])
    save_csv(OUT/"costs.csv","arm scenario trades gross fees slippage net",rows)
    info = dict(confirmed=sum(map(len,values.values())),archives=len(grouped),accounts=len(summaries),
                result=digest(OUT/"result.json"),code=digest(Path(__file__)))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
