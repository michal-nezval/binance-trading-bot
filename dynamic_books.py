"""Rebuild Binance L2 books using only Tardis rows received by each snapshot."""
import csv
import gzip
import math
import heapq

from book_dynamics import classify
from dynamic_archive import path,MINUTE,slots,resets
from dynamic_hour import OUT
from liquidity import Snapshot
from market import STEP, stamp
from report import save_csv

OFFSETS=(10,1,30,50)


def rebuild(rows,pair,times):
    bid,ask={},{}
    it=iter(times)
    sample=next(it)
    last=0
    seq=0
    snapshot=False
    have_base=False
    for row in rows:
        exchange,symbol,_,ts,flag,side,price,qty=row
        ts=int(ts)
        if exchange!="binance" or symbol!=pair or ts<last:
            raise ValueError("Invalid source or event order")
        # A local timestamp represents a complete group of updates. No future row is applied.
        while ts>sample*1000:
            if not have_base or snapshot or sample*1000-last>15_000_000 or not bid or not ask:
                raise ValueError("Missing or stale order book")
            buys=[(p,bid[p]) for p in heapq.nlargest(100,bid)]
            sells=[(p,ask[p]) for p in heapq.nsmallest(100,ask)]
            if buys[0][0]>=sells[0][0]:
                raise ValueError("Crossed book")
            yield Snapshot(pair[:-4],sample,seq,buys,sells,0.,0.,0,buys[0][0])
            sample=next(it,None)
            if sample is None:
                return
        if flag not in ("true","false") or side not in ("bid","ask"):
            raise ValueError("Unknown event type")
        if flag=="true" and not snapshot:
            bid.clear()
            ask.clear()
            have_base=True
        snapshot=flag=="true"
        last=ts
        seq+=1
        book=bid if side=="bid" else ask
        price,qty=float(price),float(qty)
        if not (0<price<math.inf and 0<=qty<math.inf):
            raise ValueError("Invalid price or size")
        if not qty:
            book.pop(price,None)
        else:
            book[price]=qty
    raise ValueError("Incomplete history")


def books(day,pair,minutes,times):
    with gzip.open(path(day,pair,minutes),"rt",encoding="ascii",newline="") as file:
        rows=csv.reader(file)
        next(rows)
        yield from rebuild(rows,pair,times)


def observed(s):
    return [s.time,s.time,s.update_id,s.bids[0][0],s.depth(s.bids)]


def filters(day,pair):
    start=stamp(day)
    times=sorted(start+i*MINUTE+offset*1000 for i in range(12,16) for offset in OFFSETS)
    snaps={s.time:s for s in books(day,pair,16,times)}
    for offset in OFFSETS:
        series=[snaps[start+i*MINUTE+offset*1000] for i in range(12,16)]
        records=list(map(observed,series[:3]))
        gate=classify(records,start+STEP,series[-1])
        yield [offset,gate,*[v for r in records for v in r[3:]],series[-1].bids[0][0],series[-1].asks[0][0]]


def run():
    matched=set(slots())
    rows=[]
    for day,pair,primary in resets():
        if primary:
            raise ValueError("Would need early release")
        try:
            items=list(filters(day,pair))
        except (OSError,ValueError) as err:
            print(day,pair,err,flush=True)
            continue
        rows.extend([day,pair,int((day,pair) in matched),*r] for r in items)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"gates.csv","day pair matched offset status bid12 depth12 bid13 depth13 bid14 depth14 bid15 ask15",rows)
    for offset in OFFSETS:
        group=[r for r in rows if r[3]==offset]
        print(offset,len(group),sum(r[4]=="pass" for r in group),[(r[0],r[4]) for r in group if r[2]])


if __name__=="__main__":
    run()
