"""Audit only. Test monthly Tardis seeds against USDC changes and a separate top-5 feed."""
from collections import Counter
from contextlib import closing
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import gzip
import hashlib
import json
import sqlite3
import argparse

from anchor32_fetch import ROOT, MONTHS, SYMBOLS, FIELDS
from history24 import connection, lower_priority
from history24_source import USDC_ROOT, USDC_OUT, target
from market import stamp
from report import save_csv, atomic

STEP = 300_000
HOUR = 12 * STEP
OUT = USDC_OUT/"anchor32"


def seed(day, symbol):
    rows = []
    for line in (ROOT/(day+".ndjson")).read_bytes().splitlines():
        if not line.strip():
            continue
        ts,body = line.split(b" ",1)
        obj = json.loads(body)
        if obj["stream"] == symbol.lower()+"@depthSnapshot":
            if obj.get("generated") is not True or not ts.startswith((day+"T00:00:").encode()):
                raise ValueError("Wrong snapshot identity")
            rows.append((ts,obj["data"]))
    if not rows:
        raise ValueError("Missing seed")
    _,raw = min(rows,key=lambda x:x[0])
    sides = {}
    for side in ("ask","bid"):
        levels = raw[side+"s"]
        book = {Decimal(p):Decimal(q) for p,q in levels}
        if (len(book)!=len(levels) or len(book)<5 or
                any(not x.is_finite() or x<=0 for pair in book.items() for x in pair)):
            raise ValueError("Invalid snapshot levels")
        sides[side]=book
    if max(sides["bid"])>=min(sides["ask"]):
        raise ValueError("Crossed snapshot")
    return int(raw["lastUpdateId"]),sides


def usable(detail):
    return (detail["updates"]>0 and detail["first_update"] is not None
            and not any(detail[k] for k in ("invalid","reversed","breaks","snapshots")))


def chain(index, day, symbol, initial):
    # This is a screening upper bound. Interior update IDs, time and depth still
    # have to be checked at replay. Never skip a missing file or a gap.
    start = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
    last = initial
    for i in range(31*24):
        current = start + timedelta(hours=i)
        if current.month!=start.month:
            return i,"next_month"
        row = index.get((current.date().isoformat(),current.hour,symbol[:-4]))
        if row is None:
            return i,"missing"
        detail,end,_ = row
        if not usable(detail) or end is None:
            return i,"other_snapshot" if detail["snapshots"] else "invalid_sequence"
        if (i==0 and not detail["first_update"]<=last+1<=end) or (
                i>0 and (detail["first_update"]!=last+1 or end<=last)):
            return i,"id_gap"
        last=end
    return 31*24,"next_month"


def top5(book, limits):
    asks = sorted(book["ask"])[:5]
    bids = sorted(book["bid"],reverse=True)[:5]
    if len(asks)!=5 or len(bids)!=5 or asks[-1]>limits[0] or bids[-1]<limits[1]:
        return None
    if bids[0]>=asks[0]:
        raise ValueError("Crossed replay")
    return tuple(x for a,b in zip(asks,bids) for x in (a,book["ask"][a],b,book["bid"][b]))


def batches(c, path, start, previous):
    # One row per changed price and 5-minute interval. Amounts are absolute.
    # Only use messages received strictly before each decision.
    rows = c.execute("""select (received_time-?)//300000000000 as slot,side,price,
        arg_max(quantity,file_row_number),min(first_update_id),max(final_update_id),
        max(received_time),arg_max(event_time,file_row_number)
        from read_parquet(?,file_row_number=true)
        where event_type='update' and final_update_id>?
        group by 1,2,3""",[start*1_000_000,str(path),previous]).fetchall()
    slots = [[] for _ in range(12)]
    for i,*row in rows:
        if not 0<=i<12:
            raise ValueError("Wrong receive hour")
        slots[i].append(row)
    return slots


def apply(book,rows,previous):
    if not rows or not min(r[3] for r in rows)<=previous+1<=max(r[4] for r in rows):
        raise ValueError("Missing bridge to previous ID")
    end = max(rows,key=lambda r:r[4])
    for side,p,q,*_ in rows:
        p,q=Decimal(p),Decimal(q)
        if q>0:
            book[side][p]=q
        else:
            book[side].pop(p,None)
    return end[4],end[5],end[6]


def reconstruct(c,day,symbol,index,count):
    prior,book = seed(day,symbol)
    limits = max(book["ask"]),min(book["bid"])
    result = {}
    for offset in range(count):
        start = stamp(day)+offset*HOUR
        current = datetime.fromtimestamp(start//1000,timezone.utc)
        d,h = current.date().isoformat(),current.hour
        detail,expected,sha = index[d,h,symbol[:-4]]
        path = target(d,h,symbol[:-4],"orderbook",quote="USDC")
        if not usable(detail) or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
            raise ValueError("Invalid hour or changed archive")
        for i,rows in enumerate(batches(c,path,start,prior),1):
            cutoff = start+i*STEP
            if not rows:
                result[cutoff] = ("empty",None,None,None)
                continue
            prior,rx,event = apply(book,rows,prior)
            if not (0<cutoff*1_000_000-rx<=3_000_000_000 and 0<=cutoff-event<=3000):
                result[cutoff] = ("stale",None,None,None)
                continue
            levels = top5(book,limits)
            result[cutoff] = ("ok" if levels else "shallow",levels,event,rx)
        if prior!=expected:
            raise ValueError("Last ID does not match index")
    return result


def reference(day,symbol,events):
    result = {}
    aligned = {}
    start = stamp(day)
    with gzip.open(ROOT/(day+"-"+symbol+".csv.gz"),"rt",encoding="ascii",newline="") as src:
        r = csv.reader(src)
        if next(r)!=FIELDS:
            raise ValueError("Wrong fields")
        prev_rx=start*1000
        last=None
        i=1
        for row in r:
            if row[:2]!=["binance",symbol] or len(row)!=len(FIELDS):
                raise ValueError("Wrong pair")
            rx=int(row[3])
            if rx<prev_rx:
                raise ValueError("Out-of-order reference")
            # Exchange timestamps in the two sources have different precision.
            # Never resolve an ambiguous millisecond by choosing the closest book.
            ms = int(row[2])//1000
            if ms in events:
                aligned[ms] = None if ms in aligned else (tuple(map(Decimal,row[4:])),rx)
            while i<=24 and rx>=(start+i*STEP)*1000:
                cut=start+i*STEP
                if last and 0<cut*1000-prev_rx<=3_000_000 and 0<=cut*1000-int(last[2])<=3_000_000:
                    result[cut]=tuple(map(Decimal,last[4:]))
                i+=1
            prev_rx,last=rx,row
        if i!=25:
            raise ValueError("Truncated reference")
    return result,aligned


def load():
    with closing(sqlite3.connect((USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        return {(d,h,a):(json.loads(j),last,sha) for d,h,a,j,last,sha in db.execute("""
            select day,h,asset,detail,last_id,digest from items i where kind='orderbook'
            and not exists(select 1 from failures f where (f.day,f.h,f.asset,f.kind)=(i.day,i.h,i.asset,i.kind))""")}


def compare(test,ref,aligned):
    for cut,(status,levels,ms,rx) in test.items():
        event_status = "unavailable"
        lead = None
        if levels:
            status="no_reference" if cut not in ref else "match" if levels==ref[cut] else "mismatch"
            baseline = aligned.get(ms)
            if baseline:
                event_status = "match" if levels==baseline[0] else "mismatch"
                lead = baseline[1]-rx//1000
        yield cut,status,event_status,lead


def main(verify,wait=False,full=False):
    lower_priority()
    index = load()
    jobs = []
    for day in MONTHS:
        for s in SYMBOLS:
            initial,_ = seed(day,s)
            hours,reason = chain(index,day,s,initial)
            jobs.append((day,s,initial,hours,reason))
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"chains.csv","day symbol last_update_id candidate_hours stopped_by",jobs)
    print("Candidate hours",sum(x[3] for x in jobs),Counter(x[4] for x in jobs),flush=True)
    if not (verify or full):
        return
    checks=[]
    coverage=[]
    import time
    with connection() as c:
        for day,s,_,hours,_ in jobs:
            if not hours:
                continue
            test=reconstruct(c,day,s,index,hours if full else min(hours,2))
            for cut,(status,levels,ms,rx) in test.items():
                coverage.append((day,s,cut,status,ms,rx,*(levels or (None,)*20)))
            test={cut:row for cut,row in test.items() if cut<=stamp(day)+2*HOUR}
            if wait:
                until=time.monotonic()+120
                while not (ROOT/(day+"-"+s+".csv.gz")).exists() and time.monotonic()<until:
                    time.sleep(2)
            ref,aligned=reference(day,s,{x[2] for x in test.values() if x[2]})
            for cut,status,event,lead in compare(test,ref,aligned):
                checks.append((day,s,(cut-stamp(day))//60_000,status,event,lead))
            if s==SYMBOLS[-1]:
                print(day,len(checks),flush=True)
    save_csv(OUT/"checks.csv","day symbol minute by_receipt by_event tardis_minus_local_us",checks)
    if full:
        save_csv(OUT/"replay.csv","seed_day symbol cutoff_ms state event_ms receipt_ns "+" ".join(FIELDS[4:]),coverage)
        print("Five-minute cuts",Counter(r[3] for r in coverage),flush=True)
    counts={str(h):{k:dict(Counter(r[i] for r in checks if (r[2]-1)//60==h))
              for i,k in ((3,"by_receipt"),(4,"by_event"))} for h in (0,1)}
    atomic(OUT/"validation.json",json.dumps(counts,indent=2))
    print(counts)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify",action="store_true")
    parser.add_argument("--wait",action="store_true")
    parser.add_argument("--full",action="store_true")
    args = parser.parse_args()
    main(args.verify,args.wait,args.full)
