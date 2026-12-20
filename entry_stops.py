"""Verify ambiguous lows inside the entry quarter before requesting a fresh sale book."""
from collections import defaultdict
from dataclasses import dataclass
from http.client import HTTPException
import json
import math

import market
from market import STEP
from report import save_csv
from spot_archive import ASSETS

SECOND=1000
TABLE="""CREATE TABLE IF NOT EXISTS entry_checks(
    account INTEGER, asset TEXT, entry INTEGER, observed INTEGER, first INTEGER, until INTEGER,
    quarter_low REAL, initial_stop REAL, raised INTEGER, current_stop REAL, traded_low REAL,
    hit INTEGER, status TEXT, PRIMARY KEY(account,asset,entry,observed))"""


@dataclass(frozen=True)
class Check:
    first:int
    until:int
    quarter_low:float
    low:float | None
    hit:int | None
    status:str


def decode(raw,start,until):
    if (start%SECOND or until%SECOND or not 0<until-start<=STEP or
            not isinstance(raw,list) or len(raw)!=(until-start)//SECOND):
        raise ValueError("Incomplete seconds")
    lows=[]
    for t,r in zip(range(start,until,SECOND),raw,strict=True):
        if not isinstance(r,list) or len(r)<9 or r[0]!=t or r[6]!=t+SECOND-1:
            raise ValueError("Unexpected second timestamp")
        op,hi,lo,cl,volume=map(float,r[1:6])
        quote=float(r[7])
        count=r[8]
        if (not 0<lo<=min(op,cl)<=max(op,cl)<=hi<math.inf or
                not 0<=volume<math.inf or not 0<=quote<math.inf or type(count)!=int or count<0
                or bool(count)!=bool(volume) or bool(volume)!=bool(quote)):
            raise ValueError("Invalid traded second")
        if count:
            lows.append((t,lo))
    return lows


def after(t):
    # A trade in the same second as a fill could have preceded it.
    return (t//SECOND+1)*SECOND


def verify(pos,low,until,trades):
    start=after(pos["entry"])
    raised=pos.get("stop_raised")
    limit=(pos["entry"]//STEP+1)*STEP
    if not start<until<=limit or until%SECOND:
        raise ValueError("Invalid stop window")
    minimum=hit=None
    for t,price in trades:
        if not start<=t<until:
            continue
        threshold=pos["prior_stop"] if raised is not None and t<after(raised) else pos["stop"]
        minimum=price if minimum is None else min(price,minimum)
        if price<=threshold and hit is None:
            hit=t
    return Check(start,until,low,minimum,hit,"hit" if hit is not None else "clear")


def collect(db,prices,boundary,observed):
    """At most one public query per affected market and quarter, shared across accounts."""
    groups=defaultdict(list)
    if observed is None or observed//STEP*STEP!=boundary:
        return {}
    current={r[0]:r[5] for r in prices or [] if len(r)>5}
    for account,state in db.execute("SELECT id,state FROM liquidity"):
        for a,p in json.loads(state)["positions"].items():
            if a not in ASSETS or p.get("entry_checked") or p.get("reason")=="Stop-loss":
                continue
            slot=p["entry"]//STEP*STEP
            if slot==boundary:
                low=current.get(a)
            else:
                row=db.execute("SELECT l FROM quotes WHERE asset=? AND t=?",(a,slot)).fetchone()
                low=row[0] if row else None
            until=min(slot+STEP,observed//SECOND*SECOND)
            if low is not None and low<=p["stop"] and after(p["entry"])<until:
                groups[a,slot,until,low].append((account,p))
    checks={}
    for (a,slot,until,low),positions in groups.items():
        start=min(after(p["entry"]) for _,p in positions)
        try:
            raw=market.get("klines",symbol=a+"USDT",interval="1s",startTime=start,
                           endTime=until-1,limit=(until-start)//SECOND)
            trades=decode(raw,start,until)
        except (ValueError,TypeError,OverflowError,OSError,HTTPException):
            # Do not suppress a current stop, timed exit or a new book on incomplete evidence.
            trades=None
        for account,p in positions:
            checks[account,a,p["entry"]]=(verify(p,low,until,trades) if trades is not None else
                                        Check(after(p["entry"]),until,low,None,None,"unverified"))
    return checks


def record(db,account,asset,now,pos,check):
    if check.until>now or check.first!=after(pos["entry"]):
        raise ValueError("Incorrect stop verification time")
    db.execute(TABLE)
    db.execute("INSERT INTO entry_checks VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (account,asset,pos["entry"],now,check.first,check.until,check.quarter_low,
                pos.get("prior_stop",pos["stop"]),pos.get("stop_raised"),pos["stop"],
                check.low,check.hit,check.status))
    if check.status=="unverified":
        pos.pop("retry",None)
    elif check.until==(pos["entry"]//STEP+1)*STEP:
        pos["entry_checked"]=True
    return check.hit is not None


def report(db,folder):
    db.execute(TABLE)
    cur=db.execute("SELECT * FROM entry_checks ORDER BY observed DESC,account,asset")
    rows=cur.fetchall()
    save_csv(folder/"entry-checks.csv"," ".join(x[0] for x in cur.description),rows)
    return [len(rows),sum(r[-1]=="hit" for r in rows),sum(r[-1]=="unverified" for r in rows)]
