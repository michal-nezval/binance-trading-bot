"""Online timestamped shock observations. Only public closed candles enter decisions."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import sqlite3
import time
import numpy as np

import observe86 as feed
import shocks103 as signals
from shocks103 import m,o


ROOT=m.BASE/"data/forward105"
OUT=m.BASE/"reports/forward105"
PLAN=json.loads((m.BASE/"plan105.json").read_text())
START=m.stamp(PLAN["start"])
DAY=86400000
MINUTE=60000
STEP=5*MINUTE
OPEN=20*MINUTE
CLOSE=1335*MINUTE
SLOTS=(CLOSE-OPEN)//STEP+1
ASSETS=m.ASSETS
FROZEN=OUT/"frozen.json"
FILES=("plan105.json","observe105.py","settle105.py","forward105.py","rebound103.py","account95.py",
       "positions95.py","shocks103.py","observe86.py","market.py","tape71.py","minute_spot.py",
       "plan40.json","plan95.json","plan103.json","model95.py","intraday40.py","fills93.py",
       "history24_source.py","market92.py","candles92.py","outcomes93.py","reports/shocks104/result.json",
       "reports/shocks104/audit.json")


def version(create=False):
    files={name:m.digest(m.BASE/name) for name in FILES}
    study=json.loads((m.BASE/"reports/shocks104/audit.json").read_text())
    m.check(study["source"]==files["reports/shocks104/result.json"],"Unverified historical comparison")
    current=dict(inputs=files,assets=list(ASSETS),plan=PLAN,slots=SLOTS)
    if create and not FROZEN.exists():
        m.check(millis()<START,"Prospective dates already started")
        OUT.mkdir(exist_ok=True,parents=True)
        m.atomic(FROZEN,json.dumps(current,indent=2))
    m.check(json.loads(FROZEN.read_text())==current,"Frozen observation sources changed")
    return m.digest(FROZEN)


def millis():
    return int(time.time()*1000)


def database(path=None):
    if path is None:
        ROOT.mkdir(exist_ok=True,parents=True)
        path=ROOT/"decisions.sqlite3"
    db=sqlite3.connect(path,timeout=10)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS observations(
            at INTEGER PRIMARY KEY, received INTEGER NOT NULL, saved INTEGER NOT NULL,
            version TEXT NOT NULL, signature TEXT NOT NULL, features TEXT NOT NULL,
            shock TEXT NOT NULL, candidate TEXT NOT NULL, missing_before INTEGER NOT NULL,
            CHECK(at%300000=0 AND at%86400000 BETWEEN 1200000 AND 80100000
                  AND at<=received AND received<=saved AND saved<at+60000 AND missing_before>=0));
        CREATE UNIQUE INDEX IF NOT EXISTS one_candidate ON observations(at/86400000) WHERE candidate!='';
        CREATE TABLE IF NOT EXISTS settlements(day INTEGER PRIMARY KEY,version TEXT NOT NULL,payload TEXT NOT NULL);
        """)
    return db


def features(panel):
    m.check(panel.shape==(20,len(ASSETS),8) and np.isfinite(panel).all(),"Missing closed candle")
    close=panel[4::5,:,3]
    active=panel[:,:,5].reshape(4,5,len(ASSETS)).sum(1)>0
    fields=dict(close=close.tolist(),active=active.tolist())
    return fields,sha256(np.ascontiguousarray(panel,dtype="<f8").tobytes()).hexdigest()


def candidate(fields):
    close=np.array(fields["close"],dtype=float)
    active=np.array(fields["active"])
    m.check(close.shape==active.shape==(4,len(ASSETS)),"Unexpected feature clock")
    event=signals.event(close,active)
    return event["asset"] if event else ""


def record(db,at,received,saved,frozen,fields,signature):
    m.check(at>=START and at%STEP==0 and OPEN<=at%DAY<=CLOSE and
            at<=received<=saved<at+MINUTE,"Invalid decision time")
    day=at-at%DAY
    shock=candidate(fields)
    with db:
        n,found=db.execute("select count(*),coalesce(max(shock!=''),0) from observations where at>=? and at<?",
                           (day,at)).fetchone()
        missing=(at-day-OPEN)//STEP-n
        m.check(not db.execute("select 1 from observations where at>? limit 1",(at,)).fetchone(),
                "Out of order observation")
        m.check(not db.execute("select 1 from settlements where day>=? limit 1",(day,)).fetchone(),
                "Day already settled")
        chosen=shock if not missing and not found else ""
        db.execute("insert into observations values(?,?,?,?,?,?,?,?,?)",
                   (at,received,saved,frozen,signature,json.dumps(fields,allow_nan=False),shock,chosen,missing))
    return chosen


def due(now,last):
    at=now//STEP*STEP
    return OPEN<=at%DAY<=CLOSE and at!=last and at+5000<=now<at+MINUTE-1500


def observe(db,frozen):
    now=feed.server_time()
    at=now//STEP*STEP
    preview=at<START
    m.check(due(now,None) or (preview and now>=at+5000),"Closed candle window unavailable")
    with ThreadPoolExecutor(max_workers=4) as pool:
        blocks=list(pool.map(lambda k:feed.latest(k,at-20*MINUTE,at,{}),ASSETS))
    fields,signature=features(np.stack(blocks,axis=1))
    received=feed.server_time()
    saved=max(millis(),received)
    deadline=at+(STEP if preview else MINUTE)-1000
    m.check(now<=received<=saved<deadline,"Expired observation")
    chosen="" if preview else record(db,at,received,saved,frozen,fields,signature)
    return dict(at=at,saved=saved,shock=candidate(fields),candidate=chosen,preview=preview)
