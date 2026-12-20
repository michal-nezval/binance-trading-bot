"""Use the existing bounded archive queue for just the requested trade legs."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import time
import numpy as np
import history24 as h
from history24_source import EARLIEST,LAST,USDC_ROOT
from minute61 import sell_time,ASSETS,PLAN,stamp,utc,digest,read,check,compare
from replay65 import OUT as SOURCE,inputs,fill
from audit62 import minute

OUT = Path("reports/depth66")
SPEC = json.loads(Path("plan66.json").read_text())


def ledger():
    check(digest(SOURCE/"trades.csv")==SPEC["ledger"],"Changed model 65")
    events = inputs()
    rows = []
    for r in read("trades.csv",SOURCE):
        if r["method"]!="directional":
            continue
        when,s = r["decision"],r["scenario"]
        d,i = stamp(when[:10]),minute(when)
        panel, = [v[3][1] for v in events[d] if v[0]==i and v[1]==r["asset"]]
        f = fill(panel,i,float(r["budget"]),s)
        delay = PLAN["scenarios"][s][0]
        sale,reason = sell_time(panel[1][:,3],i,panel[0][i+delay])
        check(reason==r["reason"] and f[0]==minute(r["entry"]) and f[1]==minute(r["last_attempt"]),"Clock mismatch")
        compare(f[7],r["net"])
        start,end = d+(i+delay)*60000,d+(sale+delay)*60000
        check(start<end<=d+f[1]*60000,"Sale mismatch")
        rows.append(dict(r,start=start,end=end))
    return rows


def key(r,side):
    when = utc(r[side])
    return when[:10],int(when[11:13]),r["asset"],"orderbook"


def allowed(job):
    return EARLIEST.isoformat()<=job[0]<=LAST.isoformat()


def wanted(rows):
    jobs = sorted({key(r,k) for r in rows for k in ("start","end") if allowed(key(r,k))})
    midnight = [job[:3] for job in jobs if job[1]==0]
    return [(*j,k) for k in ("agg","trades") for j in midnight]+jobs


def fetch(jobs):
    check(h.scheduled_quote()=="USDC" and not (USDC_ROOT/"pause").exists(),"USDC is paused")
    check(0<len(jobs)<=64,"Unexpected priority scope")
    h.lower_priority()
    with h.single_instance(h.ROOT/"worker.lock") as acquired:
        check(acquired,"Worker lock held")
        with closing(sqlite3.connect(USDC_ROOT/"index.sqlite3")) as db,h.connection() as c:
            w = h.Worker(db,c,quote="USDC")
            for block in h.weeks():
                if not db.execute("select 1 from completed where start=?",(block[0],)).fetchone():
                    w.days = block
                    break
            w.pause(1.1)
            for job in w.pipeline(jobs):
                if job[1]==0 and job[3]=="orderbook":
                    check(db.execute("select 1 from items where day=? and h=? and asset=? and kind='trades'",
                                     job[:3]).fetchone(),"Missing midnight prerequisite")
                w.process(job)
                print(job,db.execute("select size,ok from items where day=? and h=? and asset=? and kind=?",job).fetchone(),flush=True)
            w.publish(force=True)
            w.pause(1.1)


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch",action="store_true")
    args = parser.parse_args()
    jobs = wanted(ledger())
    print(len(jobs),jobs,flush=True)
    if args.fetch:
        fetch(jobs)
