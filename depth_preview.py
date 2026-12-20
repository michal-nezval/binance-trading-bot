"""Replay the clock on pre-study BBO samples. Top-of-book prices are optimistic estimates."""
import math
import sqlite3
from bisect import bisect_left
from contextlib import closing
from pathlib import Path

from depth_study import update,report,MINUTE
from liquidity import Snapshot
from market import stamp,utc
from report import save_csv
from spot_archive import ASSETS

END=stamp("2026-12-19")+(8*60+9)*MINUTE
OUT=Path("reports/daily/book-preview")


def snapshots(source,end=END):
    observed=[r[0] for r in source.execute("SELECT t FROM paper_equity WHERE account=1 AND t<? ORDER BY t",(end,))]
    # Each committed snapshot was inserted in ASSETS order. Match Binance time only
    # after the last of the eight book responses, even for closely spaced restarts.
    # Rolling retention can truncate only the oldest batch.
    batches=source.execute("SELECT * FROM tape WHERE t<? AND rowid>="
                           "(SELECT MIN(rowid) FROM tape WHERE asset=?) ORDER BY rowid",(end,ASSETS[0]))
    last=-1
    while batch:=batches.fetchmany(len(ASSETS)):
        if tuple(r[0] for r in batch)!=ASSETS:
            raise ValueError("Incomplete or reordered historical batch")
        i=bisect_left(observed,max(r[1] for r in batch))
        if i==len(observed) or observed[i]-min(r[1] for r in batch)>15000:
            continue
        if i<=last:
            raise ValueError("Ambiguous historical snapshot")
        last=i
        bucket={}
        for asset,t,seq,bid,ask,_,depth_b,depth_a,turnover,share,count,capacity in batch:
            if depth_b<=0 or depth_a<=0:
                continue
            s=Snapshot(asset,t,seq,[(bid,depth_b/bid)],[(ask,depth_a/ask)],turnover,
                       (share or 0.)*turnover,count,bid)
            if not math.isclose(s.capacity(),capacity,abs_tol=1e-7):
                raise ValueError("Inconsistent historical capacity")
            bucket[asset]=s
        if len(bucket)==len(ASSETS):
            yield observed[i],bucket


def run():
    path=OUT/"depth-study.csv"
    if path.exists():
        raise FileExistsError("Use the existing frozen preview instead of replacing its source")
    OUT.mkdir(exist_ok=True,parents=True)
    with closing(sqlite3.connect("file:data/reversal-v2.sqlite3?mode=ro",uri=True)) as src:
        samples=list(snapshots(src))
    if not samples:
        raise ValueError("No complete pre-study snapshots remain")
    with closing(sqlite3.connect(":memory:")) as db:
        for now,batch in samples:
            update(db,batch,now)
        stats=report(db,OUT,now,True)
        print(len(samples),utc(samples[0][0]),utc(now))
        rows=[]
        for h,group,total,done,wins,avg,pending in stats["rows"]:
            slots=db.execute("SELECT COUNT(DISTINCT slot) FROM depth_study WHERE horizon=? AND bucket=? "
                             "AND state='done'",(h,group)).fetchone()[0]
            rows.append([h,group,total,done,slots,pending,total-done-pending,wins,avg])
            print(*rows[-1])
        save_csv(OUT/"summary.csv","minutes group sampled complete slots pending missed wins mean",rows)


if __name__=="__main__":
    run()
