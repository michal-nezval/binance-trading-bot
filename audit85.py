"""Reconcile top-of-book signs using separate prefix queries and execution via raw ZIPs."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import math
from priority85 import OUT,BASE,proposals,key
from audit81 import verify,compare,PLAN,TICKET,read,digest,atomic,check,lower_priority
from depth84 import connection,target


def prefix(c,path,t,mode):
    # One independent query per cutoff. No pre-aggregated intervals or later rows.
    result = c.execute("""
        with events as (
          select price::double px,quantity::double q,side,event_type,file_row_number pos
          from read_parquet(?,file_row_number=true) where received_time<=?
        ), edges as (
          select min(px) filter(where side='bid' and event_type='snapshot') first_bid,
                 max(px) filter(where side='ask' and event_type='snapshot') first_ask,
                 min(px) filter(where side='ask' and q>0) min_ask,
                 max(px) filter(where side='bid' and q>0) max_bid
          from events
        ), levels as (
          select side,px,arg_max(q,pos) qty from events group by side,px
        )
        select side,px,qty from levels cross join edges where qty>0 and
          ((side='bid' and px>=if(?,first_bid,min_ask)) or
           (side='ask' and px<=if(?,first_ask,max_bid)))
        qualify row_number() over(partition by side order by if(side='ask',px,-px))<=5
    """,[str(path),t*1000000,mode=="snapshot",mode=="snapshot"]).fetchall()
    check(len(result)==10,"Insufficient levels")
    bid,ask = (math.fsum(px*q for side,px,q in result if side==label) for label in ("bid","ask"))
    return (bid-ask)/(bid+ask)


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    for path,h in result["sources"].items():
        check(digest(Path(path))==h,"Stale code")
    for path,h in result["files"].items():
        check(digest(OUT/path)==h,"Changed results")
    _,rows = proposals()
    signals = read("signals.csv",OUT)
    source = {(r["day"],int(r["hour"]),r["asset"],r["kind"]):r for r in read("inventory.csv",OUT)}
    confirmed,seen = 0,set()
    with connection() as c:
        for r,v in zip(rows,signals,strict=True):
            check((r["decision"],r["asset"])==(v["decision"],v["asset"]),"Signal mismatch")
            if v["state"]!="ok":
                check(v["accepted"]=="0","Accepted missing book")
                continue
            job = key(r,"start")
            mode = source[job]["mode"]
            path = target(*job,quote="USDC")
            if job not in seen:
                check(digest(path)==source[job]["sha"],"Bad book")
                seen.add(job)
            x = prefix(c,path,r["at"]-1000,mode)
            check(abs(x-float(v["imbalance"]))<1e-10 and int(v["accepted"])==int(x<=0),"Incorrect imbalance")
            confirmed += 1
    archives = {(r["day"],r["asset"]):r for r in read("archives.csv",BASE)}
    batches = defaultdict(list)
    orders = read("trades.csv",OUT)
    summaries = read("simulation.csv",OUT)
    check(len(summaries)==9,"Missing scenarios")
    for r in summaries:
        arm,s = r["arm"],r["scenario"]
        actual = [v for v in orders if (v["arm"],v["scenario"])==(arm,s)]
        compare(len(actual),r["trades"])
        check(not r["halt"] and r["missed"]=="0","Check halted or missed trades separately")
        cash,lock = PLAN["initial_cash"],""
        for v in signals:
            if v["decision"]<=lock or (arm!="all" and v["state"]!="ok") or (arm=="ask" and v["accepted"]=="0"):
                continue
            trade = actual.pop(0)
            check((trade["decision"],trade["asset"])==(v["decision"],v["asset"]),"Unexpected choice")
            compare(trade["budget"],min(TICKET,cash*PLAN["limit"]))
            cash += float(trade["net"])
            lock = trade["last_attempt"]
            batches[v["decision"][:10],v["asset"]].append(trade)
        check(not actual,"Extra trades")
        compare(cash-PLAN["initial_cash"],r["net"])
    with ProcessPoolExecutor(max_workers=3) as pool:
        verified = sum(len(batch) for batch in pool.map(verify,[(archives[k],v) for k,v in batches.items()]))
    check(verified==len(orders),"Missing verification")
    info = dict(confirmed=verified,books=confirmed,archives=len(batches),result=digest(OUT/"result.json"),
                code=digest(Path(__file__)),verifier=digest(Path("audit81.py")))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
