"""Reconcile chronological fills directly from archive rows and independent close prices."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from zipfile import ZipFile
from pathlib import Path
import json
import numpy as np
from intraday40 import circle
from source67 import OUT,target,inventory
from sequence67 import PLAN,TICKET,MIN,stamp,check,compare,read,atomic,digest,save_csv,lower_priority
from audit62 import minute


def take(x,start,stop,side,cap,share):
    a,b = np.searchsorted(x[:,2],[start*MIN,stop*MIN])
    total,other = 0.,0.
    first = last = None
    for qty,quote,t,flag in x[a:b]:
        if flag!=side:
            continue
        if first is None:
            first = t
        last = t
        unit,value = (qty,quote) if side else (quote,qty)
        amount = min(unit*share,cap-total)
        total += amount
        other += amount*value/unit
        if total>=cap*(1-1e-12):
            break
    check(first is not None,"Expected historical fills")
    return total,other,(first-start*MIN)/1e6,(last-start*MIN)/1e6


def verify(job):
    lower_priority()
    r,orders = job
    path = target(r)
    check(digest(path)==r["official_sha"],"Unverified archive")
    with ZipFile(path) as z,z.open(path.stem+".csv") as stream:
        x = np.loadtxt(stream,delimiter=",",usecols=(2,3,4,5),
                       converters={5:lambda flag: int(flag.lower() in ("true",b"true"))})
    d = r["day"]
    x[:,2] = x[:,2]*(1000 if d<"2025-01-01" else 1)-stamp(d)*1000
    start = (int(d[8:])-1)*1440
    close = circle(r["asset"],d[:7])[start:start+1440,3]
    for row in orders:
        i = minute(row["decision"])
        delay,share,slip = PLAN["scenarios"][row["scenario"]]
        fee = PLAN["fee"]
        first = i+delay
        compare(first,minute(row["entry"]))
        spent,qty,begin,done = take(x,first,first+1,0,float(row["budget"])/(1+fee)/(1+slip),share)
        paid = spent*(1+fee)*(1+slip)
        end = PLAN["last_sell_decision"]*15
        ids = np.arange(i+15,end+1,15)
        declines = np.diff(close[ids-1])<0
        decline = ids[2:][declines[:-1]&declines[1:]]
        stops = np.unique(np.r_[ids,end])
        risk = stops[close[stops-1]<=spent/qty*(1-PLAN["stop"])]
        when,_,why = min([(end,2,"close")]+[(k,0,"risk") for k in risk[:1]]+[(k,1,"decline") for k in decline[:1]])
        check(why==row["reason"],"Exit trigger mismatch")
        sale = int(when)+delay
        sold,value,opening,finish = take(x,sale,1440,1,qty,share)
        net = value*(1-slip)*(1-fee)-paid
        for field,v in dict(cost=paid,qty=qty,residual=qty-sold,proceeds_before_costs=value,net=net,
                            buy_first_s=begin,buy_last_s=done,sell_first_s=opening,sell_last_s=finish).items():
            compare(row[field],v)
        compare(minute(row["last_attempt"]),sale+int(finish//60))
    return len(orders)


def key(r):
    return r["scenario"],r["decision"],r["asset"]


def main():
    lower_priority()
    rows = read("trades.csv",OUT)
    fixed = {key(r):r for r in read("fixed.csv",OUT)}
    by_day = defaultdict(list)
    cash = defaultdict(lambda:PLAN["initial_cash"])
    last = defaultdict(str)
    for r in rows:
        s = r["scenario"]
        check(last[s]<r["decision"] and r["decision"][:10]==r["last_attempt"][:10],"Position overlap")
        compare(min(TICKET,cash[s]*PLAN["limit"]),r["budget"])
        cash[s] += float(r["net"])
        last[s] = r["last_attempt"]
        by_day[r["decision"][:10],r["asset"]].append(r)
    for r in read("simulation.csv",OUT):
        compare(cash[r["scenario"]]-PLAN["initial_cash"],r["net"])
    jobs = [(r,by_day[r["day"],r["asset"]]) for r in inventory() if (r["day"],r["asset"]) in by_day]
    with ProcessPoolExecutor(max_workers=3) as pool:
        count = sum(pool.map(verify,jobs))
    check(count==len(rows),"Missing fills")
    paired = []
    for r in read("orders.csv",Path("reports/depth66")):
        if (r["source"],r["size"],r["common"])==("with_updates","cost","1"):
            base = fixed[key(r)]
            compare(r["original_net"],base["net65"])
            paired.append([*key(r),r["offset_ms"],base["net65"],base["net67"],r["net"]])
    save_csv(OUT/"paired.csv","scenario decision asset offset_ms minute65 sequential67 book66",paired)
    info = dict(confirmed=count,files=len(jobs),entry_changes=len(set(fixed)^{key(r) for r in rows}),
                trigger_changes=sum(r["reason65"]!=r["reason67"] for r in fixed.values()),
                trades=digest(OUT/"trades.csv"),audit=digest(Path(__file__)))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
