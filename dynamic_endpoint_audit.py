"""Second reconstruction of each fill with known L2 coverage and independent arithmetic."""
import csv
import gzip
import math
from concurrent.futures import ProcessPoolExecutor

from dynamic_archive import path
from dynamic_endpoint_fills import OUT,span,MINUTE,stamp
from report import save_csv
from ws_replay import Side
from ws_paper import BUY,SELL


def snapshots(day,pair,times):
    remaining=iter(times)
    sample=next(remaining)
    prior=seq=0
    snapshot=False
    sides={}
    with gzip.open(path(day,pair,span(day,pair)),"rt",encoding="ascii",newline="") as src:
        rows=csv.reader(src)
        next(rows)
        for exchange,symbol,_,ts,flag,side,p,q in rows:
            receipt=int(ts)
            if exchange!="binance" or pair!=symbol or receipt<prior:
                raise ValueError("Invalid L2 stream")
            while receipt>sample*1000:
                if snapshot or sample*1000-prior>15000000 or not sides:
                    raise ValueError("Unavailable book")
                levels=[]
                for key in ("bid","ask"):
                    half=sides[key]
                    levels.append([(k*half.sign,half.sizes[k]) for k in half.keys[:100] if k<=half.edge])
                yield sample,seq,*levels
                sample=next(remaining,None)
                if sample is None:
                    return
            if flag=="true" and not snapshot:
                sides={"bid":Side(-1),"ask":Side(1)}
            snapshot=flag=="true"
            sides[side].change(float(p),float(q),snapshot)
            prior=receipt
            seq+=1
    raise ValueError("Incomplete history")


def rows(name):
    with (OUT/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def verify(result):
    day,pair=result["day"],result["pair"]
    events={int(r["ms"]):r for r in rows("book_events.csv") if r["day"]==day}
    start=stamp(day)
    times=range(start+12*MINUTE+10000,max(events)+1,MINUTE)
    balance=qty=0.
    seen=shallow=0
    target=None
    crossed_at=None
    buy_time=None
    for t,seq,bids,asks in snapshots(day,pair,times):
        if not bids or (asks and bids[0][0]>=asks[0][0]):
            return [day,pair,len(times),shallow,seen,None,"unknown_best",t]
        n=min(len(bids),len(asks))
        if n<100:
            shallow+=1
            if t<start+16*MINUTE or len(bids)<100:
                return [day,pair,len(times),shallow,seen,None,"unknown_entry_depth",t]
        if target is not None and bids[0][0]>=target and crossed_at is None:
            crossed_at=t
        if t not in events:
            continue
        seen+=1
        r=events[t]
        buy=r["side"]=="BUY"
        if seq!=int(r["seq"]) or buy!=(seen==1):
            raise ValueError("Wrong event sequence")
        remaining=float(r["quantity"])
        qty+=remaining if buy else -remaining
        total=0.
        for price,size in (asks if buy else bids):
            take=min(remaining,size)
            total+=take*price
            remaining-=take
            if remaining<=1e-12:
                break
        amount=total*(BUY if buy else SELL)
        if buy:
            buy_time=t
            target=total/qty*1.006
        if remaining>1e-12 or abs(amount-float(r["value"]))>1e-8:
            raise ValueError("Incorrect depth or value")
        balance+=-amount if buy else amount
    if seen!=len(events) or abs(qty)>1e-10 or abs(balance-float(result["net_book"]))>1e-8:
        raise ValueError("Repricing mismatch")
    status="verified"
    if shallow:
        # A partial ask side after buying cannot support a complete two-sided replay.
        # Validate a sale using known bids only for the fixed, five-part target
        # before the hourly review. That branch never consumes asks or mid-price.
        sales=sorted(t for t in events if t>buy_time)
        if (crossed_at is None or sales!=[crossed_at+i*MINUTE for i in range(5)]
                or sales[-1]>=buy_time+60*MINUTE
                or any(abs(float(events[t]["quantity"])*5-float(events[buy_time]["quantity"]))>1e-10
                       for t in sales)
                or any(events[t]["reason"]!="Výběr zisku" for t in sales)):
            return [day,pair,len(times),shallow,seen,None,"unverified_exit",None]
        status="bid_only_after_entry"
    return [day,pair,len(times),shallow,seen,balance,status,None]


def run():
    with ProcessPoolExecutor(max_workers=3) as pool:
        data=list(pool.map(verify,rows("books.csv")))
    if len(data)!=13:
        raise ValueError("Incomplete ledger")
    save_csv(OUT/"audit.csv","day pair observations shallow events net_usdt status rejected_ms",data)
    verified=[r for r in data if r[6]=="verified"]
    print(len(verified),[math.fsum(r[i] for r in verified) for i in range(2,6)])
    if sum(r[4] for r in data)!=len(rows("book_events.csv")) or any(r[5] is None for r in data):
        raise ValueError("Unconfirmed fills")
    print("All fill prices",len(data),math.fsum(r[5] for r in data))
    for r in data:
        if r[6]!="verified":
            print(r)


if __name__=="__main__":
    run()
