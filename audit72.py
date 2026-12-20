"""Verify first crossing, latency and cash using the complete, independent raw tape."""
from collections import defaultdict,deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZipFile
import json
import numpy as np
from confirm72 import (OUT,SPEC,ASSETS,DATES,PLAN,MIN,stamp,utc,digest,check,compare,read,atomic,
                       lower_priority,original,save_csv)
from tape71 import bars,inventory,TICKET
from audit62 import minute
from audit67 import take


def verify(job):
    source,requests = job
    lower_priority()
    p = Path(source["path"])
    check(digest(p)==source["sha"],"Bad source")
    _,raw = bars(source["asset"],source["day"])
    with ZipFile(p) as z,z.open(p.stem+".csv") as stream:
        x = np.loadtxt(stream,delimiter=",",usecols=(2,3,4,5),
                       converters={5:lambda flag: int(flag.lower() in ("true",b"true"))})
    x[:,2] -= stamp(source["day"])*1000
    costs = []
    for r,first in requests:
        delay,share,slip = PLAN["scenarios"][r["scenario"]]
        fee = PLAN["fee"]
        paid = float(r["budget"])
        spent,qty,_,_ = take(x,first,first+1,0,paid/(1+slip)/(1+fee),share)
        compare(qty,r["qty"])
        compare(spent*(1+fee)*(1+slip),r["cost"])
        grid = np.arange(minute(r["decision"])+15,PLAN["last_sell_decision"]*15+1,15)
        c = raw[grid-1,3]
        risks = grid[c<=spent/qty*(1-PLAN["stop"])]
        lower = np.diff(c)<0
        falls = grid[2:][lower[1:]&lower[:-1]]
        when,_,why = min([(grid[-1],2,"close")]+[(v,0,"risk") for v in risks[:1]]+[(v,1,"decline") for v in falls[:1]])
        check(why==r["reason"],"Exit mismatch")
        sale = int(when)+delay
        sold,value,_,finish = take(x,sale,1440,1,qty,share)
        compare(minute(r["last_attempt"]),sale+int(finish//60))
        compare(qty-sold,r["residual"])
        compare(value,r["proceeds_before_costs"])
        gross = value-spent
        fees = fee*(spent*(1+slip)+value*(1-slip))
        friction = slip*(spent+value)
        compare(gross-fees-friction,r["net"])
        costs.append((r["method"],r["scenario"],gross,fees,friction,float(r["net"])))
    return costs


def main():
    lower_priority()
    cfg = json.loads((OUT/"result.json").read_text())
    check(cfg["code"]==digest(Path("confirm72.py")) and cfg["spec"]==SPEC,"Changed model")
    for f,h in cfg["files"].items():
        check(digest(OUT/f)==h,"Changed results")
    p = original()
    groups,logs,orders = defaultdict(list),defaultdict(deque),defaultdict(deque)
    for name,dest in (("decisions.csv",logs),("trades.csv",orders)):
        for r in read(name,OUT):
            dest[r["method"],r["scenario"]].append(r)
    checked = 0
    accounts = read("simulation.csv",OUT)
    keys = {(m,s) for m in ("up","down") for s in PLAN["scenarios"]}
    check({(r["method"],r["scenario"]) for r in accounts}==keys and len(accounts)==len(keys),"Missing accounts")
    sources = {(r["day"],r["asset"]):r for r in inventory(p)}
    market = {}
    for pair in sources:
        prior,raw = bars(pair[1],pair[0])
        market[pair] = prior,raw.copy()
    for summary in accounts:
        m,s = k = summary["method"],summary["scenario"]
        delay = PLAN["scenarios"][s][0]
        compare(len(orders[k]),summary["trades"])
        cash,locked,missed = PLAN["initial_cash"],"",0
        halt = summary["halt"].split(" ",1)[-1]
        for d,i in np.argwhere(p.max(2)>0):
            start = int(i)*15
            now = utc(int(DATES[d])+start*60000)
            if now<=locked or (halt and now>halt):
                continue
            pair = now[:10],ASSETS[p[d,i].argmax()]
            r = logs[k].popleft()
            check((r["decision"],r["asset"])==(now,pair[1]),"Missing proposal")
            prior,raw = market[pair]
            base = raw[start-1,3] if start else prior
            ix = np.arange(start,start+15)
            ix = ix[ix+1+delay+1<=start+15]
            diff = raw[ix,3]-base
            hits = np.flatnonzero((np.abs(diff)>=SPEC["move"]*base-1e-12*base)&(raw[ix,6]>0))
            direction = ("up" if diff[hits[0]]>0 else "down") if len(hits) else "none"
            check(r["side"]==direction,"Wrong first crossing")
            if len(hits):
                compare(r["confirmation_minute"],ix[hits[0]]+1)
            else:
                check(not r["confirmation_minute"],"Unexpected crossing")
            checked += 1
            if direction!=m:
                check(r["filled"]=="0","Wrong direction bought")
                continue
            first = int(ix[hits[0]])+1+delay
            if raw[first,7]==0:
                check(r["filled"]=="0","No support")
                missed += 1
                continue
            order = orders[k].popleft()
            check(r["filled"]=="1" and order["decision"]==now and order["asset"]==pair[1],"Different order")
            compare(order["forecast_bp"],p[d,i].max())
            compare(order["budget"],min(TICKET,cash*PLAN["limit"]))
            compare(minute(order["entry"]),first)
            groups[pair].append((order,first))
            locked = order["last_attempt"]
            cash += float(order["net"])
        compare(missed,summary["missed"])
        compare(cash-PLAN["initial_cash"],summary["net"])
    check(not any(logs.values()) and not any(orders.values()),"Outstanding events")
    amounts = defaultdict(list)
    with ProcessPoolExecutor(max_workers=3) as pool:
        for result in pool.map(verify,[(sources[k],batch) for k,batch in groups.items()]):
            for m,s,*values in result:
                amounts[m,s].append(values)
    rows = [[*k,len(v),*np.sum(v,axis=0)] for k,v in sorted(amounts.items())]
    save_csv(OUT/"costs.csv","method scenario trades gross fees slippage net",rows)
    count = sum(map(len,amounts.values()))
    compare(count,sum(int(r["trades"]) for r in accounts))
    result = dict(confirmed=count,decisions=checked,archives=len(groups),code=digest(Path(__file__)))
    atomic(OUT/"audit.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    main()
