"""Forward-only labels from observed books. These independent probes never modify account holdings."""
import math

from market import STEP,utc
from report import save_csv
from spot_archive import DAY

MINUTE=60000
HORIZONS=(15,60,210)
BUDGET=250.
LAG=30000
TOLERANCE=120000
TABLE="""CREATE TABLE IF NOT EXISTS depth_study(
    slot INTEGER, asset TEXT, horizon INTEGER, observed INTEGER, seq INTEGER,
    bid_share REAL, taker_share REAL, spread_bp REAL, turnover REAL, bucket TEXT,
    state TEXT, entry INTEGER, entry_id INTEGER, qty REAL, paid REAL,
    finished INTEGER, exit_id INTEGER, proceeds REAL, gain REAL,
    PRIMARY KEY(slot,asset,horizon))"""


def signal(book):
    bid=book.depth(book.bids)
    ask=book.depth(book.asks)
    share=bid/(bid+ask) if bid+ask else None
    flow=book.taker/book.volume if book.volume else None
    group="mixed"
    if share is None or flow is None:
        group="unknown"
    elif share>=.6 and flow>.5:
        group="buyers"
    elif share<=.4 and flow<.5:
        group="sellers"
    return share,flow,group


def update(db,books,now):
    from liquidity import BUFFER,FEE,fill_buy,sweep
    db.execute(TABLE)
    db.execute("CREATE INDEX IF NOT EXISTS depth_open ON depth_study(state,entry)")
    slot=now//STEP*STEP
    before=db.total_changes
    if now-slot<=TOLERANCE:
        for asset,b in books.items():
            share,flow,group=signal(b)
            for h in HORIZONS:
                # Leave room to submit and sell within this UTC day, even with sampling delays.
                if slot%DAY+h*MINUTE>DAY-STEP:
                    continue
                db.execute("INSERT OR IGNORE INTO depth_study "
                           "(slot,asset,horizon,observed,seq,bid_share,taker_share,spread_bp,turnover,bucket,state) "
                           "VALUES(?,?,?,?,?,?,?,?,?,?,'watch')",
                           (slot,asset,h,now,b.update_id,share,flow,b.spread*10000,b.volume,group))
    pending=db.execute("SELECT rowid,asset,horizon,state,observed,seq,entry,entry_id,qty,paid "
                       "FROM depth_study WHERE state IN ('watch','open')").fetchall()
    for rowid,asset,h,state,observed,seq,entry,entry_id,qty,paid in pending:
        b=books[asset]
        if state=="watch":
            if now>observed+TOLERANCE:
                db.execute("UPDATE depth_study SET state='missed_entry' WHERE rowid=?",(rowid,))
            elif now>=observed+LAG and b.update_id>seq:
                buy=fill_buy(b,BUDGET)
                if not buy:
                    db.execute("UPDATE depth_study SET state='no_buy',entry=?,entry_id=? WHERE rowid=?",
                               (now,b.update_id,rowid))
                else:
                    db.execute("UPDATE depth_study SET state='open',entry=?,entry_id=?,qty=?,paid=? WHERE rowid=?",
                               (now,b.update_id,*buy,rowid))
            continue
        due=entry+h*MINUTE
        if now>due+TOLERANCE or now//DAY!=entry//DAY:
            db.execute("UPDATE depth_study SET state='missed_exit' WHERE rowid=?",(rowid,))
        elif now>=due and b.update_id>entry_id:
            amount,value=sweep(b.bids,qty,False)
            if not math.isclose(amount,qty,rel_tol=1e-10,abs_tol=1e-12):
                db.execute("UPDATE depth_study SET state='no_sale',finished=?,exit_id=? WHERE rowid=?",
                           (now,b.update_id,rowid))
                continue
            net=value*(1-FEE)*(1-BUFFER)
            db.execute("UPDATE depth_study SET state='done',finished=?,exit_id=?,proceeds=?,gain=? WHERE rowid=?",
                       (now,b.update_id,net,net/paid-1,rowid))
    return db.total_changes!=before


def report(db,folder,now,changed):
    path=folder/"depth-study.csv"
    since=now//DAY*DAY-29*DAY
    if changed or not path.exists():
        rows=db.execute("SELECT * FROM depth_study WHERE slot>=? ORDER BY slot,asset,horizon",(since,))
        save_csv(path," ".join(d[0] for d in rows.description),rows)
    stats=db.execute("""SELECT horizon,bucket,COUNT(*),COUNT(gain),SUM(CASE WHEN gain>0 THEN 1 ELSE 0 END),
                       AVG(gain),SUM(CASE WHEN state IN ('watch','open') THEN 1 ELSE 0 END)
                       FROM depth_study WHERE slot>=? GROUP BY horizon,bucket ORDER BY horizon,bucket""",
                     (since,)).fetchall()
    return dict(rows=stats,start=utc(db.execute("SELECT MIN(observed) FROM depth_study").fetchone()[0] or now))
