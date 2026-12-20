"""Screen saved top-of-book and aggregate depth for retry feasibility, without trading."""
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path
import sqlite3

from depth_preview import snapshots
from engine import CAPITAL
from liquidity import RULES,VOLUME_SHARE
from market import STEP,utc
from report import save_csv
from spot_archive import ASSETS,DAY

MINUTE=60000
OUT=Path("reports/daily/retry")


def potential(slot,books,limit):
    """Upper bound in USDT before charges, conditional on a primary signal."""
    if not books or books[0][0]-slot>=MINUTE:
        return "missing_first",0.,0.,0.
    first,s=books[0]
    ceiling=min(limit,s.volume*VOLUME_SHARE/15,.35*CAPITAL/RULES.costs.buy)
    initial=min(ceiling,s.capacity())
    remain=ceiling-initial
    result=(initial,ceiling)
    if initial<10:
        return "no_fill",*result,0.
    if remain<10:
        return "no_room",*result,0.
    for now,b in books[1:]:
        if now>=slot+2*MINUTE:
            break
        if b.bids[0][0]<=s.asks[0][0]*(1+RULES.costs.slip)*(1-RULES.stop):
            return "stop",*result,0.
        if (now-slot>=MINUTE and MINUTE<=b.time-slot<2*MINUTE and
                b.time-first>=30000 and b.update_id>s.update_id):
            extra=min(remain,b.capacity())
            if extra<10:
                return "no_liquidity",*result,0.
            return "possible",*result,extra
    return "missing_second",*result,0.


def measure(db):
    caps={(t,a):v for t,a,v in db.execute("SELECT t,asset,cap FROM peer_signals")}
    slots=defaultdict(list)
    last=None
    for now,batch in snapshots(db,2**63-1):
        if now%STEP<2*MINUTE:
            slots[now//STEP*STEP].append((now,batch))
        if last is None:
            start=(now//STEP+1)*STEP
        last=now
    if last is None:
        return
    for slot in range(start,last-2*MINUTE+1,STEP):
        for asset in ASSETS:
            books=[(t,b[asset]) for t,b in slots[slot]]
            ref=slot if slot%DAY==STEP else slot-STEP
            cap=caps.get((ref,asset))
            if not books or books[0][0]-slot>=MINUTE:
                result=("missing_first",0.,0.,0.)
            elif cap is None:
                result=("missing_history",0.,0.,0.)
            else:
                result=potential(slot,books,cap)
            yield [utc(slot),asset,*result]


def run():
    with closing(sqlite3.connect("file:data/reversal-v2.sqlite3?mode=ro",uri=True)) as db:
        db.execute("BEGIN")
        rows=list(measure(db))
    if not rows:
        raise ValueError("No complete windows available")
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"depth.csv","slot_utc asset status first_usdt ceiling_usdt additional_usdt",rows)
    print(rows[0][0],rows[-1][0],len(rows)//len(ASSETS),Counter(r[2] for r in rows))
    print("Examples",[r for r in rows if r[2]=="possible"][-3:])


if __name__=="__main__":
    run()
