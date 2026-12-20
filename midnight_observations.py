"""Read-only diagnostic of account 22's gate across observed quarter-hours."""
from bisect import bisect_left,bisect_right
from contextlib import closing
from dataclasses import dataclass
import sqlite3
import statistics

from book_dynamics import classify
from daily_policy import SYMBOLS
from liquidity import MAX_SPREAD,FEE,BUFFER
from market import STEP,HOUR,utc
from midnight_drill import DB,MIN,OUT,check,clone
from report import save_csv
from spot_archive import DAY


@dataclass(frozen=True)
class Point:
    time:int
    update_id:int
    bid:float
    ask:float
    depth:float
    capacity:float


def align(times,rows):
    """Only unambiguous books within the live engine's 15-second clock tolerance."""
    stamps=[r.time for r in rows]
    check(stamps==sorted(stamps),"Unsorted observations")
    result={}
    used=set()
    for now in times:
        lo=bisect_left(stamps,now-15000)
        hi=bisect_right(stamps,now+15000)
        if hi-lo==1 and lo not in used:
            result[now]=rows[lo]
            used.add(lo)
    return result


def first(times,start,stop):
    i=bisect_left(times,start)
    if i<len(times) and times[i]<=stop:
        return times[i]


def inspect(times,books,due):
    now=first(times,due,due+2*MIN)
    if now is None:
        return "late",None,[]
    intervals=[]
    for start in range(due-3*MIN,due,MIN):
        i=bisect_left(times,start+MIN)-1
        if i<0 or times[i]<start or times[i] not in books:
            return "missing",now,intervals
        t=times[i]
        r=books[t]
        intervals.append([t,r.time,r.update_id,r.bid,r.depth])
    if now not in books:
        return "missing",now,intervals
    return classify(intervals,due,books[now]),now,intervals


def analyze(db,diagnostics=None):
    times=[t for t, in db.execute("SELECT t FROM paper_equity WHERE account=1 ORDER BY t")]
    check(bool(times),"Missing observation clock")
    tape={}
    for a in SYMBOLS:
        tape[a]=align(times,[Point(*r) for r in db.execute(
            "SELECT t,seq,bid,ask,bid_depth,capacity FROM tape WHERE asset=? ORDER BY t",(a,))])
    closes={(a,t):c for a,t,c in db.execute("SELECT asset,t,c FROM quotes")}
    records=[]
    # Each window is a separate hypothetical observation, regardless of earlier positions.
    for ranking in range(((times[0]+STEP-1)//STEP)*STEP,times[-1]-STEP-2*MIN+1,STEP):
        due=ranking+STEP
        if first(times,ranking,due-1) is None:
            continue
        if not all((a,t) in closes for a in SYMBOLS for t in (ranking-17*STEP,ranking-STEP)):
            continue
        a=min(SYMBOLS,key=lambda x:closes[x,ranking-STEP]/closes[x,ranking-17*STEP])
        books=tape[a]
        status,now,rows=inspect(times,books,due)
        if diagnostics is not None:
            for other in SYMBOLS:
                condition,_,samples=inspect(times,tape[other],due)
                if condition not in ("pass","weak"):
                    continue
                price=samples[0][3]<=samples[1][3]<=samples[2][3]
                growth=samples[0][4]<samples[1][4]<samples[2][4]
                check((price and growth)==(condition=="pass"),"Inconsistent gate classification")
                diagnostics.append([utc(ranking),other,int(a==other),int(price),int(growth),int(price and growth),
                                    *[r[3] for r in samples],*[r[4] for r in samples]])
        mark=None
        usable=False
        if now in books:
            p=books[now]
            usable=p.capacity>=10 and 2*(p.ask-p.bid)/(p.ask+p.bid)<=MAX_SPREAD
            end=first(times,now+HOUR,now+HOUR+2*MIN)
            if usable and end in books and books[end].update_id>p.update_id:
                # Top-of-book proxy, not a fill or a realized return.
                mark=books[end].bid*(1-FEE)*(1-BUFFER)/(p.ask*(1+FEE)*(1+BUFFER))-1
        records.append([utc(ranking),utc(due),int(ranking%DAY==0),a,status,int(usable),mark,now,
                        *([r[2] for r in rows]+[None]*(3-len(rows)))])
    return records


def run():
    diagnostics=[]
    with closing(sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True)) as src,closing(clone(src)) as db:
        records=analyze(db,diagnostics)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"quarters.csv","ranking_utc due_utc midnight asset gate can_quote hour_mark entry_clock_ms "
             "seq12 seq13 seq14",records)
    groups=[]
    for status in ("pass","weak","missing","late"):
        part=[r for r in records if r[4]==status]
        marks=[r[6] for r in part if r[6] is not None]
        groups.append([status,len(part),sum(r[5] for r in part),len(marks),sum(x>0 for x in marks),
                       statistics.mean(marks) if marks else None,statistics.median(marks) if marks else None])
        print(groups[-1])
    save_csv(OUT/"gates.csv","gate windows can_quote marks positive mean median",groups)
    save_csv(OUT/"conditions.csv","ranking_utc asset selected bid_held depth_grew passed bid12 bid13 bid14 "
             "depth12 depth13 depth14",diagnostics)
    for selected in (1,0):
        subset=[r for r in diagnostics if r[2]==selected]
        print("selected",selected,len(subset),[sum(r[i] for r in subset) for i in (3,4,5)])


if __name__=="__main__":
    run()
