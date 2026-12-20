"""Reconcile live study observations to archived best prices, depth and turnover."""
from contextlib import closing
import math
from pathlib import Path
import sqlite3

from depth_pairs import compare
from depth_study import BUDGET
from liquidity import FEE,BUFFER
from market import utc
from report import save_csv
from spot_archive import DAY

OUT=Path("reports/reversal")
BUY=(1+FEE)*(1+BUFFER)
SELL=(1-FEE)*(1-BUFFER)


def check(r,tape):
    def book(at,seq):
        b=tape[r["asset"],r[seq]]
        if abs(b["t"]-r[at])>15000:
            raise ValueError("Book does not match observation time")
        return b
    observation=book("observed","seq")
    total=observation["bid_depth"]+observation["ask_depth"]
    share=observation["bid_depth"]/total if total else None
    if share!=r["bid_share"] or observation["buy_ratio"]!=r["taker_share"]:
        raise ValueError("Signal inputs differ from tape")
    buy=book("entry","entry_id")
    amount=r["paid"]/BUY
    price=amount/r["qty"]
    if not (math.isclose(amount,min(buy["capacity"],BUDGET/BUY),abs_tol=1e-8)
            and amount>=10-1e-8 and price>=buy["ask"]*(1-1e-10)):
        raise ValueError("Impossible purchase or capacity")
    entry_bp=max(0.,(price/buy["ask"]-1)*10000)
    if r["state"]!="done":
        return entry_bp,None,None
    sale=book("finished","exit_id")
    avg=r["proceeds"]/(SELL*r["qty"])
    best=sale["bid"]*SELL/(buy["ask"]*BUY)-1
    if not 0<avg<=sale["bid"]*(1+1e-10) or r["gain"]>best+1e-10:
        raise ValueError("Impossible sale against best bid")
    return entry_bp,max(0.,(1-avg/sale["bid"])*10000),best


def audit(db):
    now=db.execute("SELECT MAX(t) FROM paper_equity WHERE account=1").fetchone()[0]
    since=now//DAY*DAY-29*DAY
    rows=list(db.execute("SELECT * FROM depth_study WHERE slot>=? ORDER BY slot,horizon,asset",(since,)))
    compare(rows)
    needed={(r["asset"],r[key]) for r in rows if r["state"] in ("done","open")
            for key in ("seq","entry_id","exit_id") if r[key] is not None}
    tape={}
    for b in db.execute("SELECT * FROM tape WHERE t>=?",(since-15000,)):
        key=b["asset"],b["seq"]
        if key in needed:
            if key in tape:
                raise ValueError("Duplicate observation")
            tape[key]=b
    for r in rows:
        if r["state"] in ("done","open"):
            elapsed=(r["finished"]-r["entry"])/1000 if r["finished"] is not None else None
            yield [utc(r["slot"]),r["asset"],r["horizon"],r["state"],r["bucket"],r["gain"],*check(r,tape),
                   (r["entry"]-r["observed"])/1000,elapsed]


if __name__=="__main__":
    with closing(sqlite3.connect("file:data/reversal-v2.sqlite3?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute("BEGIN")
        rows=list(audit(db))
    save_csv(OUT/"depth-audit.csv","slot_utc asset horizon state group net buy_impact_bp sell_impact_bp "
             "best_price_net entry_delay_seconds elapsed_seconds",rows)
    print("Verified",len(rows),"including",sum(r[3]=="done" for r in rows),"settled outcomes")
