"""Use the existing public archive worker to fetch the hours of the frozen ledger first."""
import json
import sqlite3
import time
import logging
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError, URLError
from zipfile import BadZipFile

import history24 as h
from history24_source import EARLIEST, LAST, USDC_ROOT
from windows33 import ledger, SOURCE
from periodic27 import utc, digest

PLAN = json.loads(Path("plan36.json").read_text())
OUT = Path("reports/paired36")


def key(row,side):
    when = utc(int(row[side+"_ms"])+PLAN["delay_ms"])
    return when[:10],int(when[11:13]),row["asset"],"orderbook"


def wanted():
    if digest(SOURCE)!=PLAN["ledger"]:
        raise ValueError("Changed trade list")
    orders = ledger("USDC")
    jobs = {}
    for r in reversed(orders):
        pair = [key(r,s) for s in ("start","end")]
        if all(EARLIEST.isoformat()<=j[0]<=LAST.isoformat() for j in pair):
            for job in pair:
                jobs[job] = None
    midnight = [j[:3] for j in jobs if j[1]==0]
    return [(*j,kind) for kind in ("agg","trades") for j in midnight]+list(jobs)


def fetch(w):
    items = wanted()
    errors = 0
    # Leave the regular task's current week visible while prefilling future hours.
    for days in h.weeks():
        if not w.db.execute("select 1 from completed where start=?",(days[0],)).fetchone():
            w.days = days
            break
    for i,job in enumerate(w.pipeline(items),1):
        w.pause(0)
        try:
            if job[1]==0 and job[3]=="orderbook" and not w.db.execute(
                    "select 1 from items where day=? and asset=? and kind='trades'",
                    (job[0],job[2])).fetchone():
                w.pending.pop(job,None)
                raise ValueError("Missing hour-zero prerequisite")
            w.process(job)
            errors = 0
        except (HTTPError,URLError,TimeoutError,ConnectionError,FileNotFoundError,ValueError,BadZipFile) as exc:
            with w.db:
                w.db.execute("insert or replace into failures values(?,?,?,?,?)",(*job,str(exc)[:240]))
            print(job,exc,flush=True)
            w.used = h.usage("USDC")
            if isinstance(exc,HTTPError) and exc.code in (429,503):
                w.pause(max(90,w.transfer.until-time.monotonic()))
            if not isinstance(exc,HTTPError) or exc.code not in (404,410):
                errors += 1
                if errors>=6:
                    raise
        w.publish(note=f"Přednostní kontrola hodin pokusu 36, {i} z {len(items)}.")
        if i%20==0 or i==len(items):
            print(i,len(items),flush=True)
    w.publish(force=True)


def main():
    if not h.STOP.exists() or (USDC_ROOT/"pause").exists() or (USDC_ROOT/"finished").exists():
        raise RuntimeError("USDC collection inactive")
    h.lower_priority()
    with h.single_instance(h.ROOT/"worker.lock") as acquired:
        if not acquired:
            raise RuntimeError("Archive lock held")
        with closing(sqlite3.connect(USDC_ROOT/"index.sqlite3")) as db,h.connection() as c:
            w = h.Worker(db,c,quote="USDC")
            try:
                fetch(w)
            except h.Paused:
                w.publish("paused",force=True)
                return
            except Exception:
                w.publish("retry",note="Kontrola přednostních hodin přerušena.",force=True)
                raise
    print("Continuing weekly USDC queue",flush=True)
    h.main("USDC")


if __name__=="__main__":
    main()
