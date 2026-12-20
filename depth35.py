"""Cost probes in the USDC L2 archive. No trading signals, orders or account access."""
from contextlib import closing
from pathlib import Path
import sqlite3
import json
import math
import numpy as np

from history24 import connection, segments, HOUR, lower_priority
from history24_source import USDC_ROOT, target
from periodic27 import ASSETS, FEE, STEP, digest, stamp, utc, save_csv, atomic, edge
from liquidity import sweep

OUT = Path("reports/depth35")
DAYS = ["2026-11-01","2026-11-02"]
BUDGET = 125.
MAX_AGE = 3000


def walk(bids,asks):
    """Same snapshot, both legs. Fee charged on each side, spread charged once."""
    if not asks or not bids or bids[0][0]>=asks[0][0]:
        raise ValueError("Invalid book")
    mid = (asks[0][0]+bids[0][0])/2
    spread = 1e4*(asks[0][0]-bids[0][0])/mid
    qty,paid = sweep(asks,BUDGET/(1+FEE),True)
    sold,received = sweep(bids,qty,False)
    if not math.isclose(paid*(1+FEE),BUDGET,abs_tol=1e-8) or sold<qty*(1.-1e-9):
        return spread,None,None
    required = 1e4*(BUDGET/(received*(1-FEE))-1)
    depth = min(sum(p*q for p,q in levels if abs(p/mid-1)<=.001) for levels in (bids,asks))
    return spread,required,depth


def probes(c,path,start):
    # Keep the last update of each price received by each cutoff. An explicit
    # zero size removes a level. The initial snapshot provides the coverage limits.
    times = start+60000+np.arange(4,dtype=np.int64)*STEP
    query = """with events as (
        select if(event_type='snapshot',-1,ceil((received_time-?)/900000000000.0)::int) as part,
           side,price::double as px,quantity::double as qty,file_row_number as pos,
           received_time as rx,event_time as ts
        from read_parquet(?,file_row_number=true) where received_time<=?)
        select part,side,px,arg_max(qty,pos),max(rx),arg_max(ts,pos)
        from events group by part,side,px"""
    data = c.execute(query,[int(times[0])*1000000,str(path),int(times[-1])*1000000]).fetchall()
    packs = {k:[] for k in range(-1,4)}
    for k,*r in data:
        packs[k].append(r)
    sides = {"bid":{},"ask":{}}
    rx = ts = 0
    for k,changes in packs.items():
        for side,px,qty,arrival,event in changes:
            if arrival>=rx:
                rx,ts = arrival,event
            if qty>0:
                sides[side][px] = qty
            else:
                sides[side].pop(px,None)
        if k==-1:
            floor,ceiling = min(sides["bid"]),max(sides["ask"])
            continue
        at = int(times[k])
        if rx>at*1000000:
            raise ValueError("Future quote")
        age = at-ts
        if age<0 or age>MAX_AGE:
            yield at,"stale",age,None,None,None
            continue
        bids = sorted(((p,q) for p,q in sides["bid"].items() if p>=floor),reverse=True)
        asks = sorted((p,q) for p,q in sides["ask"].items() if p<=ceiling)
        if not bids or not asks or bids[0][0]>=asks[0][0]:
            yield at,"invalid",age,None,None,None
            continue
        spread,cost,depth = walk(bids,asks)
        yield at,("ok" if cost is not None else "partial"),age,spread,cost,depth


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    uri = (USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro"
    with closing(sqlite3.connect(uri,uri=True)) as db:
        db.execute("begin")
        accepted = {(s.day,s.asset,h) for s in segments(db,DAYS,require_raw=True)
                    for h in range(24) if s.start<=stamp(s.day)+h*HOUR<s.stop}
        hashes = {(d,a,h):sha for d,a,h,sha in db.execute(
          "select day,asset,h,digest from items where day between ? and ? and kind='orderbook'",DAYS)}
    if len(hashes)!=len(DAYS)*24*len(ASSETS):
        raise ValueError("Pilot not yet complete")
    rows = []
    with connection() as c:
        for i,((day,a,h),sha) in enumerate(sorted(hashes.items())):
            start = stamp(day)+h*HOUR
            if (day,a,h) not in accepted:
                rows.extend([[a,utc(start+k*STEP+60000),"excluded",None,None,None,None] for k in range(4)])
                continue
            path = target(day,h,a,"orderbook",quote="USDC")
            if digest(path)!=sha:
                raise ValueError("Changed book")
            for at,kind,age,spread,cost,depth in probes(c,path,start):
                rows.append([a,utc(at),kind,age,spread,cost,depth])
            if (i+1)%64==0:
                print(i+1,flush=True)
    if len(rows)!=len(hashes)*4:
        raise ValueError("Unexpected count")
    summary = []
    for a in (*ASSETS,"all"):
        sample = [r for r in rows if a=="all" or r[0]==a]
        valid = [r for r in sample if r[2]=="ok"]
        counts = [sum(r[2]==k for r in sample) for k in ("excluded","stale","invalid","partial","ok")]
        if sum(counts)!=len(sample) or not valid:
            raise ValueError("No valid data")
        spread,cost,depth = np.array([r[4:] for r in valid]).T
        summary.append([a,len(sample),*counts,np.median(spread),np.median(cost),np.quantile(cost,.95),
                        int(sum(cost>edge())),np.median(depth)])
        print(summary[-1],flush=True)
    save_csv(OUT/"probes.csv","asset time_utc state age_ms spread_bp required_bp thinner_visible_10bp",rows)
    save_csv(OUT/"summary.csv","asset total excluded stale invalid partial valid median_spread_bp median_required_bp p95_required_bp over_model median_visible_10bp",summary)
    atomic(OUT/"inputs.json",json.dumps(dict(days=DAYS,fee=FEE,budget=BUDGET,max_age=MAX_AGE,
        sources={s:digest(Path(s)) for s in ("depth35.py","liquidity.py","history24.py")},
        hours=[[*k,v,k in accepted] for k,v in sorted(hashes.items())]),indent=2))


if __name__=="__main__":
    main()
