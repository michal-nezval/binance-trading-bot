"""Replay a fixed price improvement rule on archived top quotes. Never book a trade."""
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path
import sqlite3
import statistics

from daily_policy import SYMBOLS
from depth_preview import snapshots
from depth_study import MINUTE
from liquidity import BUFFER,FEE
from market import STEP,utc
from report import save_csv

OUT=Path("reports/daily/evening-bid")
BUDGET=125.


def quote_window(slot,books):
    """Compare equal budgets using minute 1 as the reference and minute 12 as the deadline."""
    minutes={}
    previous=None
    for now,b in books:
        minute=(now-slot)//MINUTE
        if minute not in (1,2,3,4,5,6,7,8,9,10,12) or minute in minutes:
            continue
        if (b.time-slot)//MINUTE!=minute:
            continue
        if previous is not None and (b.update_id<=previous.update_id or b.time-previous.time<30000):
            return ["stale",None,None,None,None,None,None]
        minutes[minute]=previous=b
    if len(minutes)!=11:
        return ["gap",None,None,None,None,None,None]
    ref=minutes[1].mid
    bid=ref*(1-.0015)
    if minutes[2].asks[0][0]<=bid:
        route,k="arrival",12
    else:
        k=next((i for i in range(3,11) if minutes[i].asks[0][0]<bid*(1-.0001)),12)
        route="through" if k<12 else "deadline"
    if min(minutes[i].capacity() for i in {1,k,12})<BUDGET:
        return ["capacity",k,ref,None,None,None,None]
    def price(i):
        return minutes[i].asks[0][0]*(1+FEE)*(1+BUFFER)
    initial,delayed=price(1),price(12)
    candidate=bid*(1+FEE) if k<12 else delayed
    return [route,k,ref,initial,delayed,candidate,10000*(initial-candidate)/initial]


def measure(db):
    windows=defaultdict(list)
    last=None
    for now,batch in snapshots(db,2**63-1):
        if last is None:
            start=(now//STEP+1)*STEP
        last=now
        windows[now//STEP*STEP].append((now,batch))
    if last is None:
        return
    for slot in range(start,last-13*MINUTE+1,STEP):
        for asset in SYMBOLS:
            yield [utc(slot),asset,*quote_window(slot,[(t,b[asset]) for t,b in windows[slot]])]


def run():
    with closing(sqlite3.connect("file:data/reversal-v2.sqlite3?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        rows=list(measure(db))
    if not rows:
        raise ValueError("No complete time slots yet")
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"book.csv","slot_utc asset route minute reference immediate delayed candidate savings_bp",rows)
    print(rows[0][0],rows[-1][0],Counter(r[2] for r in rows))
    for symbol in (*SYMBOLS,"all"):
        sample=[r for r in rows if r[-1] is not None and (symbol=="all" or r[1]==symbol)]
        if sample:
            gains=[r[-1] for r in sample]
            print(symbol,len(sample),sum(x>0 for x in gains),sum(r[2]=="through" for r in sample),
                  round(statistics.mean(gains),3),round(statistics.median(gains),3),
                  round(statistics.mean(10000*(r[6]-r[7])/r[6] for r in sample),3))


if __name__=="__main__":
    run()
