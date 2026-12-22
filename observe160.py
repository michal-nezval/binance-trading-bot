"""Persist time-bounded model decisions without changing observer 105."""
import json
import sqlite3
import zlib
import numpy as np
import context160 as ctx
import shadow139 as base
from context160 import ROOT,OUT,ASSETS,m,w,MINUTE,STEP,utc
from observe105 import DAY,START
from shadow139 import digest

MODEL=m.BASE/"reports/regime157/model.json"
LEDGER=ROOT/"screen.sqlite3"
PIN=OUT/"frozen.json"
LOAD=lambda path:json.loads(path.read_text(encoding="utf-8"))


def version(create=False):
    shadow,frozen=base.version()
    names=("plan160.json","context160.py","observe160.py","settle160.py","forward160.py","regime157.py",
           "fit157.py","recovery131.py","learn106.py","reports/regime157/model.json","reports/regime157/result.json",
           "reports/regime157/audit.json","reports/capacity158/result.json","reports/capacity158/audit.json")
    hashes={name:m.digest(m.BASE/name) for name in names}
    for path in ("regime157","capacity158"):
        u="reports/"+path+"/"
        m.check(LOAD(m.BASE/u/"audit.json")["source"]==hashes[u+"result.json"],"Unverified reference")
    m.check(LOAD(MODEL)["code"]["regime157.py"]==hashes["regime157.py"] and
            LOAD(m.BASE/"reports/regime157/result.json")["code"]["reports/regime157/model.json"]==m.digest(MODEL)
            and m.stamp(LOAD(m.BASE/"plan160.json")["start"])==START,"Unexpected screen")
    pin=dict(begin=START,shadow=shadow,source=frozen,files=hashes,assets=list(ASSETS))
    if create and not PIN.exists():
        m.check(w.millis()<START,"Measurement started")
        OUT.mkdir(exist_ok=True,parents=True)
        with PIN.open("x",encoding="utf8") as file:
            json.dump(pin,file,indent=2)
    m.check(LOAD(PIN)==pin,"Frozen screen changed")
    return m.digest(PIN),frozen


def upstream():
    path=(w.ROOT/"decisions.sqlite3").resolve().as_uri()+"?mode=ro"
    return sqlite3.connect(path,uri=True,timeout=2)


def database(path=LEDGER):
    db=sqlite3.connect(path,timeout=5)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS screen(
            at INTEGER PRIMARY KEY, saved INTEGER NOT NULL, payload TEXT NOT NULL, sha TEXT NOT NULL, context BLOB NOT NULL,
            CHECK(at%300000=0 AND at<=saved AND saved<at+60000));
        CREATE UNIQUE INDEX IF NOT EXISTS single_screen ON screen(at/86400000);
        CREATE TABLE IF NOT EXISTS results(day INTEGER PRIMARY KEY,payload TEXT NOT NULL,sha TEXT NOT NULL);
        """)
    return db


def validate(row,frozen):
    at,received,saved,ver,signature,text,shock,chosen,missing=row
    m.check(at>=START and at%STEP==0 and w.OPEN<=at%DAY<=w.CLOSE and
            at<=received<=saved<at+MINUTE and ver==frozen and not missing and chosen in ASSETS and
            chosen==shock==w.candidate(json.loads(text)),"Invalid 105 proposal")
    return at,chosen


def record(db,row,panel,model,version_id,frozen,received,clock=w.millis):
    at,asset=validate(row,frozen)
    m.check(row[2]<=received<at+MINUTE,"Late public data")
    prediction=ctx.predict(panel,ASSETS.index(asset),model)
    blob=zlib.compress(np.ascontiguousarray(panel,dtype="<f8").tobytes(),1)
    item=dict(at=at,asset=asset,received=received,version=version_id,source=digest(row),
              context=ctx.signature(at,panel),**prediction)
    with db:
        db.execute("begin immediate")
        m.check(not db.execute("select 1 from results where day>=? limit 1",(at-at%DAY,)).fetchone() and
                not db.execute("select 1 from screen where at>=? limit 1",(at,)).fetchone(),"Already recorded")
        saved=max(received,clock())
        item["saved"]=saved
        m.check(saved<at+MINUTE-1500,"Decision expired")
        db.execute("insert into screen values(?,?,?,?,?)",(at,saved,json.dumps(item,allow_nan=False),digest(item),blob))
        m.check(clock()<at+MINUTE-500,"Write expired")
    return item


def check(db,row,model,version_id,frozen):
    at,asset=validate(row,frozen)
    record=db.execute("select saved,payload,sha,context from screen where at=?",(at,)).fetchone()
    if record is None:
        return None
    saved,text,sha,blob=record
    panel=np.frombuffer(zlib.decompress(blob),dtype="<f8").reshape(ctx.HISTORY,len(ASSETS),8)
    item=json.loads(text)
    m.check(digest(item)==sha and item["context"]==ctx.signature(at,panel) and item["at"]==at and
            item["asset"]==asset and item["source"]==digest(row) and item["version"]==version_id and
            row[2]<=item["received"]<=item["saved"]==saved<at+MINUTE-1500,"Corrupt decision")
    pred=ctx.predict(panel,ASSETS.index(asset),model)
    m.check(pred["take"]==item["take"],"Entry changed")
    for field in ("probability","features","value"):
        np.testing.assert_allclose(item[field],pred[field],atol=1e-12,rtol=1e-12)
    return item


def observe(source,db,model,version_id,frozen,now):
    at=now//STEP*STEP
    if not (at>=START and w.OPEN<=at%DAY<=w.CLOSE and at+5000<=now<at+MINUTE-3000):
        return None
    row=source.execute("select * from observations where at=? and candidate!=''",(at,)).fetchone()
    if not row or db.execute("select 1 from screen where at=?",(at,)).fetchone():
        return None
    validate(row,frozen)
    old=ctx.read()
    m.check(0<=at-old[0]<=1000*MINUTE,"Context stale")
    start=w.feed.server_time()
    m.check(row[2]<=start<at+MINUTE-2000,"Proposal expired")
    panel=ctx.panel(at,old)
    received=w.feed.server_time()
    m.check(start<=received and not ctx.PAUSE.exists() and not ctx.STOP.exists(),"Stopped")
    return record(db,row,panel,model,version_id,frozen,received)
