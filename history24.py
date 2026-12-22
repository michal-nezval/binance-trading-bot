"""Resumable, low priority local acquisition of a bounded Binance Spot research archive."""
from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from collections import deque
from itertools import groupby
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta, date
from hashlib import sha256
import json
import csv
from decimal import Decimal
from io import TextIOWrapper
from zipfile import ZipFile
import logging
from logging.handlers import RotatingFileHandler
import os
import shutil
import sqlite3
import sys
import time
from urllib.error import HTTPError, URLError
from zipfile import BadZipFile

from history24_source import (ASSETS, BASE, ROOT, OUT, PAYLOAD, MAX, STOP, START, directory, output,
                              aggregate, parquet, target, weeks, check_space, usage, Full)
from paper_runner import single_instance
from quality24_check import audit, stamp, HOUR, lower_priority
from quality24_trades import match
from history24_transfer import Transfer, THREADS, local_key
from report import atomic, save_csv

STATUS = ROOT/"status.json"
FINISH = ROOT/"finished"
SLICE = 24*len(ASSETS)
LOG = logging.getLogger("history24")


def connection():
    sys.path.insert(0,str(BASE/"data/quality24/packages"))
    import duckdb
    return duckdb.connect(config={"threads":2,"memory_limit":"800MB","max_temp_directory_size":"0B",
                                  "autoinstall_known_extensions":False,"autoload_known_extensions":False})


def inventory(db):
    db.execute("""CREATE TABLE IF NOT EXISTS items(
      day TEXT,h INTEGER,asset TEXT,kind TEXT,size INTEGER,mtime INTEGER,digest TEXT,
      ok INTEGER,detail TEXT,first_id INTEGER,last_id INTEGER,
      PRIMARY KEY(day,h,asset,kind))""")
    db.execute("""CREATE TABLE IF NOT EXISTS failures(
      day TEXT,h INTEGER,asset TEXT,kind TEXT,reason TEXT,PRIMARY KEY(day,h,asset,kind))""")
    db.execute("CREATE TABLE IF NOT EXISTS completed(start TEXT PRIMARY KEY,ready INTEGER)")
    db.commit()


def validate_book(c,job,p,*,quote="USDT"):
    d,h,_ = job
    row = audit(c,job,p,quote=quote)
    start = stamp(d)+h*HOUR
    # A missing snapshot is never treated as an empty book.
    wrong,first_update = c.execute("""select count(*) filter(where rx<? or rx>=?
          or (kind='update' and (t<? or t>=?))),
          first(first_id order by pos) filter(where kind='update') from msgs""",
          [start*1000000,(start+HOUR)*1000000,start-60000,start+HOUR+60000]).fetchone()
    ok = bool(row[8] and row[13] is not None and row[14] is not None and row[7]==1
              and not wrong and not any(row[i] for i in (6,9,10,11,12)))
    info = dict(levels=row[5],snapshots=row[7],updates=row[8],breaks=row[9],reversed=row[10],
                invalid=row[6]+row[11]+row[12]+wrong,first_update=first_update,
                seconds=row[15],max_idle_s=row[18])
    return row[4],ok,info,row[13],row[14]


def validate_prints(c,job,p,*,quote="USDT"):
    day,_,asset = job
    official = target(day,0,asset,"agg",quote=quote)
    result = match(c,asset,day=day,p=p,path=official,quote=quote)
    _,groups,matched,expected,actual,missing,extra,duplicates,bad = result
    ok = bool(groups and matched==groups and actual==expected and not any(result[5:]))
    info = dict(groups=groups,matched=matched,expected=expected,actual=actual,
                missing=missing,extra=extra,duplicates=duplicates,wrong=bad)
    return sha256(p.read_bytes()).hexdigest(),ok,info,None,None


def verify_raw(raw_path,agg_path,start,*,full_day=False):
    """Reconcile a full Binance day, or just the interior of the sampled first hour."""
    lo, hi = ((start*1000,(start+24*HOUR)*1000) if full_day else
              ((start+1000)*1000,(start+HOUR-1000)*1000))
    with ZipFile(raw_path) as raw, ZipFile(agg_path) as agg, \
            TextIOWrapper(raw.open(raw_path.stem+".csv"),encoding="ascii") as prints, \
            TextIOWrapper(agg.open(agg_path.stem+".csv"),encoding="ascii") as groups:
        def period(source,index):
            for r in csv.reader(source):
                if full_day and not lo<=int(r[index])<hi:
                    raise ValueError("Trade outside UTC day")
                if int(r[index])>=hi:
                    return
                if int(r[index])>=lo:
                    yield r
        trades = period(prints,4)
        total = count = 0
        previous = None
        prior_time = prior_group = None
        for gid,price,qty,first,last,t,side,_ in period(groups,5):
            if full_day and (int(first)>int(last) or Decimal(price)<=0 or Decimal(qty)<=0
                    or side.lower() not in ("true","false") or
                    (prior_time is not None and (int(t)<prior_time or int(gid)!=prior_group+1))):
                raise ValueError("Invalid Binance aggregate sequence")
            prior_time,prior_group = int(t),int(gid)
            amount = Decimal(0)
            for i in range(int(first),int(last)+1):
                row = next(trades,None)
                if (not row or int(row[0])!=i or (previous is not None and i!=previous+1)
                        or Decimal(row[1])!=Decimal(price) or int(row[4])//1000!=int(t)//1000
                        or row[5].lower()!=side.lower() or (full_day and Decimal(row[2])<=0)):
                    raise ValueError(f"Binance trade mismatch {i}")
                previous = i
                amount += Decimal(row[2])
                total += 1
            if amount!=Decimal(qty):
                raise ValueError(f"Binance volume mismatch {first}")
            count += 1
        if not total or next(trades,None) is not None:
            raise ValueError("Unexpected trade count")
    return dict(matched=count,actual=total)


def tasks(days):
    for day in days:
        for a in ASSETS:
            yield day,0,a,"agg"
    for day in days:
        for a in ASSETS:
            yield day,0,a,"trades"
    for day in days:
        for a in ASSETS:
            yield day,0,a,"raw"
    for day in days:
        for h in range(24):
            for a in ASSETS:
                yield day,h,a,"orderbook"


def assess(db,days):
    rows = db.execute("""select day,h,asset,kind,ok,first_id,last_id from items
        where day between ? and ? order by day,h,asset""",(days[0],days[-1])).fetchall()
    books = {}
    trades = {}
    for d,h,a,k,ok,first,last in rows:
        if k=="orderbook":
            books[d,h,a] = (ok,first,last)
        else:
            trades[d,a,k] = ok
    joins = []
    summary = []
    for day in days:
        for a in ASSETS:
            total = good = 0
            for h in range(24):
                key = day,h,a
                if key not in books:
                    continue
                total += 1
                ok,first,last = books[key]
                prior = (day,h-1,a) if h else ((date.fromisoformat(day)-timedelta(days=1)).isoformat(),23,a)
                prev = books.get(prior)
                if h==0 and day==days[0]:
                    prev = db.execute("""select ok,first_id,last_id from items where day=? and h=?
                        and asset=? and kind='orderbook'""",prior).fetchone()
                if prev and prev[0] and ok and prev[2]!=first:
                    joins.append([day,h,a,prev[2],first])
                good += ok
            original = trades.get((day,a,"trades"))
            fallback = int(original==0 and trades.get((day,a,"raw"),0))
            summary.append([day,a,total,good,trades.get((day,a,"agg"),0),original or 0,fallback])
    return summary,joins


def acceptable(summary,joins):
    # Flag isolated discontinuities explicitly. Never count them as continuous training paths.
    return (bool(summary) and all(total==24 and good>=23 and agg and (trades or raw)
            for d,a,total,good,agg,trades,raw in summary)
            and len(joins)<=len(summary)//4)


@dataclass(frozen=True)
class Segment:
    """Verified consecutive books for one pair, contained in one UTC day."""
    day: str
    asset: str
    start: int
    stop: int

    @property
    def earliest(self):
        return self.start+15*60_000

    @property
    def cutoff(self):
        return self.stop-65*60_000

    def permits(self,decision,closed):
        return self.earliest<=decision<self.cutoff and decision<closed<self.stop


def segments(db,days,*,require_raw=False):
    """Build an allowlist from positive evidence. No bridging hours, pairs or days."""
    records = db.execute("""select day,asset,h,kind,ok,first_id,last_id from items i
        where day between ? and ? and not exists (
          select 1 from failures f where (f.day,f.h,f.asset,f.kind)=(i.day,i.h,i.asset,i.kind))
        order by day,asset,h""",(days[0],days[-1]))
    books,checks = {},{}
    for day,a,h,kind,ok,first,last in records:
        if kind=="orderbook":
            if ok and first is not None and last is not None and last>=first:
                books[day,a,h]=(first,last)
        else:
            checks[day,a,kind]=ok
    for day in days:
        midnight=stamp(day)
        for a in ASSETS:
            original=checks.get((day,a,"trades"))
            if require_raw and not checks.get((day,a,"raw")):
                continue
            if not checks.get((day,a,"agg")) or not (original or checks.get((day,a,"raw"))):
                continue
            start=prev=None
            for h in range(25):
                pair=books.get((day,a,h)) if h<24 and (h or original) else None
                t=midnight+h*HOUR
                if start is not None and (not pair or pair[0]!=prev):
                    window=Segment(day,a,start,t)
                    if window.earliest<window.cutoff:
                        yield window
                    start=None
                if pair:
                    if start is None:
                        start=t
                    prev=pair[1]


def save_segments(db,days,path,*,quote="USDT"):
    windows=list(segments(db,days,require_raw=quote=="USDC"))
    save_csv(path,"day asset start_ms end_exclusive_ms first_decision_ms cutoff_exclusive_ms",
             ((s.day,s.asset,s.start,s.stop,s.earliest,s.cutoff) for s in windows))
    return len(windows)


def capacity_usdc(db,cap):
    """Include all stored data, including rejected books. Never scale up priority-only dates."""
    plan = {d for block in weeks() for d in block}
    sizes = db.execute("""select day,sum(size) from items
        group by day having count(*)=? and count(*) filter(where kind='orderbook')=?
        and count(*) filter(where kind='raw')=? and count(*) filter(where kind='agg')=?
        and count(*) filter(where kind='trades')=?""",
        (SLICE+3*len(ASSETS),SLICE,len(ASSETS),len(ASSETS),len(ASSETS)))
    complete = [size for day,size in sizes if day in plan]
    estimate = round(sum(complete)*len(plan)/len(complete)) if len(complete)>=7 else None
    return dict(days=len(complete),target=len(plan),bytes=sum(complete),estimate=estimate,
                headroom=None if estimate is None else cap-estimate)


def report(db,state,days,used,note="",*,quote="USDT",other=0,authenticated_files=0,access="anonymous"):
    out = OUT if quote=="USDT" else output(quote)
    rows = db.execute("select kind,count(*),sum(ok) from items group by kind").fetchall()
    totals = {kind:[n,valid] for kind,n,valid in rows}
    summary,joins = assess(db,days)
    failures = db.execute("select * from failures where day between ? and ? order by day,h,asset limit 30",
                          (days[0],days[-1])).fetchall()
    history = db.execute("select start,ready from completed order by rowid desc").fetchall()
    count = save_segments(db,days,out/"current_segments.csv",quote=quote)
    data = dict(state=state,now=int(time.time()*1000),used=used,cap=PAYLOAD-other,quote=quote,other=other,
        start=days[0],end=days[-1],goal=len(days)*SLICE,books=sum(x[2] for x in summary),
        good=sum(x[3] for x in summary),total=totals,errors=failures,joins=len(joins),
        note=note,summary=summary,completed=len(history),history=history,segments=count,
        partial=sum(not ready for _,ready in history),access=access,authenticated_files=authenticated_files)
    if quote=="USDC":
        data["capacity"] = capacity_usdc(db,data["cap"])
    payload = json.dumps(data,ensure_ascii=False).replace("<",r"\u003c")
    atomic(directory(quote)/"status.json",payload)
    template = (BASE/"history24.html").read_text(encoding="utf-8")
    atomic(out/"archive.html",template.replace("__DATA__",payload))
    return data


def export(db,days,*,quote="USDT"):
    summary,joins = assess(db,days)
    name = (OUT if quote=="USDT" else output(quote))/days[0]
    name.mkdir(exist_ok=True,parents=True)
    save_csv(name/"pairs.csv","day asset hours verified official trade_match binance_fallback",summary)
    save_csv(name/"joins.csv","day hour asset prior_id snapshot_id",joins)
    save_segments(db,days,name/"segments.csv",quote=quote)
    missing=db.execute("select * from failures where day between ? and ? order by day,h,asset",
                       (days[0],days[-1])).fetchall()
    save_csv(name/"missing.csv","day hour asset kind error",missing)
    save_csv(name/"files.csv","day hour asset source bytes mtime_ns sha256 verified audit snapshot_id last_id",
             db.execute("select * from items where day between ? and ? order by day,h,asset,kind",
                        (days[0],days[-1])))
    if quote=="USDC" and db.execute("""select count(*) from items where day between ? and ?
                and kind='raw' and ok=1""",(days[0],days[-1])).fetchone()[0]!=len(days)*len(ASSETS):
        return False
    return not missing and acceptable(summary,joins)


class Paused(Exception):
    pass


class Worker:
    def __init__(self,db,c,*,quote="USDT",key=None):
        self.db,self.c = db,c
        self.quote=quote
        self.root=directory(quote)
        self.other=usage("USDT" if quote=="USDC" else "USDC")
        self.used = usage(quote)
        self.published = self.measured = 0
        self.transfer = Transfer(self.pause,key=key,quote=quote)
        self.pending = {}
        self.days = next(weeks())

    def pause(self,seconds):
        until = time.monotonic()+seconds
        while True:
            if (self.root/"pause").exists() or (self.quote=="USDC" and not STOP.exists()):
                raise Paused
            left = until-time.monotonic()
            if left<=0:
                return
            time.sleep(min(left,1))

    def publish(self,state="running",note="",force=False):
        if force or time.monotonic()-self.published>=25:
            if force or time.monotonic()-self.measured>=300:
                self.used = usage(self.quote)
                self.measured = time.monotonic()
            report(self.db,state,self.days,self.used,note,quote=self.quote,other=self.other,
                   access="jwt" if self.transfer.key else "anonymous",
                   authenticated_files=self.transfer.authenticated_files)
            self.published = time.monotonic()

    def needed(self,item):
        day,h,a,kind=item
        if kind=="raw" and self.quote=="USDT" and not self.db.execute("""select 1 from items where day=? and asset=?
                 and kind='trades' and ok=0""",(day,a)).fetchone():
            return False
        p=target(*item,quote=self.quote)
        return not p.exists() or (kind in ("agg","raw") and not p.with_suffix(".zip.CHECKSUM").exists())

    def pipeline(self,items):
        # Never prefetch a fallback until the trade comparisons have committed.
        # Only the main thread touches files, DuckDB, SQLite or disk accounting.
        with ThreadPoolExecutor(max_workers=THREADS) as pool:
            try:
                for kind,group in groupby(items,key=lambda item:item[3]):
                    queue=deque()
                    for item in group:
                        self.pause(0)
                        if self.needed(item):
                            check_space(self.used+self.other,MAX+1024,shutil.disk_usage(self.root).free)
                            self.pending[item]=pool.submit(self.transfer.get,item)
                        queue.append(item)
                        if len(queue)>=THREADS:
                            yield queue.popleft()
                    while queue:
                        yield queue.popleft()
            finally:
                for job in self.pending.values():
                    job.cancel()
                self.pending.clear()

    def process(self,item):
        day,h,a,kind = item
        future=self.pending.pop(item,None)
        job = (day,h,a)
        if kind=="raw" and self.quote=="USDT" and not self.db.execute("""select 1 from items where day=? and asset=?
                 and kind='trades' and ok=0""",(day,a)).fetchone():
            return
        p = target(*item,quote=self.quote)
        old = self.db.execute("""select size,mtime,digest from items
            where day=? and h=? and asset=? and kind=?""",item).fetchone()
        existing = p.stat().st_size if p.exists() else 0
        if old and p.exists():
            st = p.stat()
            if old[:2]==(st.st_size,st.st_mtime_ns):
                with self.db:
                    self.db.execute("delete from failures where day=? and h=? and asset=? and kind=?",item)
                return
            if sha256(p.read_bytes()).hexdigest()!=old[2]:
                raise ValueError(f"Změnil se soubor {p.name}")
        if old:
            self.db.execute("delete from items where day=? and h=? and asset=? and kind=?",item)
            self.db.commit()
        check_space(self.used+self.other,MAX+1024,shutil.disk_usage(self.root).free)
        payload=future.result() if future is not None else None
        self.pause(0)
        check_space(self.used+self.other,MAX+1024,shutil.disk_usage(self.root).free)
        if kind in ("agg","raw"):
            p,digest = aggregate(day,a,kind,payload=payload,quote=self.quote)
            info = verify_raw(p,target(day,0,a,"agg",quote=self.quote),stamp(day),
                              full_day=self.quote=="USDC") if kind=="raw" else {}
            result = digest,True,info,None,None
        else:
            p = parquet(*item,payload=payload,quote=self.quote)
            result = (validate_book if kind=="orderbook" else validate_prints)(self.c,job,p,quote=self.quote)
        digest,ok,info,first,last = result
        if kind=="orderbook" and h==0 and self.db.execute("""select 1 from items where
                day=? and asset=? and kind='trades' and ok=0""",(day,a)).fetchone():
            info["excluded_due_to_trade_gap"] = True
            ok = False
        st = p.stat()
        self.used += st.st_size-existing+1024
        with self.db:
            self.db.execute("insert or replace into items values(?,?,?,?,?,?,?,?,?,?,?)",
                (*item,st.st_size,st.st_mtime_ns,digest,int(ok),json.dumps(info),first,last))
            self.db.execute("delete from failures where day=? and h=? and asset=? and kind=?",item)
        if not ok:
            LOG.warning("Excluded %s %s",item,info)

    def work(self):
        for days in weeks():
            self.days = days
            if self.db.execute("select 1 from completed where start=?",(days[0],)).fetchone():
                continue
            self.publish(force=True)
            LOG.info("Checking %s to %s",days[0],days[-1])
            remaining = list(tasks(days))
            for attempt in range(3):
                retry = []
                consecutive = 0
                for item in self.pipeline(remaining):
                    self.pause(0)
                    try:
                        self.process(item)
                        consecutive = 0
                    except (Full,Paused):
                        raise
                    except (HTTPError,URLError,TimeoutError,ConnectionError,FileNotFoundError,
                            ValueError,BadZipFile) as exc:
                        reason = str(exc)[:240]
                        LOG.warning("%s: %s",item,reason)
                        with self.db:
                            self.db.execute("insert or replace into failures values(?,?,?,?,?)",(*item,reason))
                        self.used = usage(self.quote)
                        retry.append(item)
                        consecutive += 1
                        if isinstance(exc,HTTPError) and exc.code in (429,503):
                            delay = (exc.headers or {}).get("Retry-After","90")
                            self.pause(max(90,int(delay) if delay.isdigit() else 90))
                        if consecutive>=6 and not (isinstance(exc,HTTPError) and exc.code in (404,410)):
                            raise RuntimeError("Šest neúspěšných kontrol za sebou. Zkusím znovu později.") from exc
                    self.publish()
                if not retry:
                    break
                # Retry dependencies in order, including a fallback that was not
                # known to be necessary until the trade file became available.
                remaining = list(dict.fromkeys(retry+[(d,h,a,"raw") for d,h,a,k in retry if k=="trades"]))
                if attempt<2:
                    self.pause(60*(attempt+1))
            # Collection progress is independent of the original quality gate.
            # Only the exported per-pair windows can be used for future replay.
            ready = export(self.db,days,quote=self.quote)
            with self.db:
                self.db.execute("insert into completed values(?,?)",(days[0],int(ready)))
            LOG.info("Archived %s, weekly check %s",days[0],"passed" if ready else "partial")
        self.publish("done","Všechna plánovaná období byla zkontrolována.",True)
        return "done"


def pilot_usdc(worker):
    day = worker.days[0]
    for kind,h in (("agg",0),("trades",0),("raw",0),("orderbook",0),("orderbook",1)):
        jobs = [(day,h,a,kind) for a in ASSETS]
        for item in worker.pipeline(jobs):
            worker.process(item)
            print(item,worker.db.execute("select size,ok from items where day=? and h=? and asset=? and kind=?",item).fetchone(),flush=True)
        worker.publish("running",force=True)
    worker.publish("review","Vzorek je stažen. Čeká na kontrolu před pokračováním.",True)
    return "review"


def main(quote="USDT",pilot=False):
    os.chdir(BASE)
    root = directory(quote)
    finish = root/"finished"
    if pilot and quote!="USDC":
        raise ValueError("Unexpected pilot market")
    if quote=="USDC" and not STOP.exists():
        raise RuntimeError("Pause the USDT archive first")
    root.mkdir(exist_ok=True,parents=True)
    output(quote).mkdir(exist_ok=True,parents=True)
    if (root/"pause").exists() or (finish.exists() and finish.read_text(encoding="utf-8").strip()!="review"):
        return
    lower_priority()
    # One OS lock for both quotes so only one anonymous download queue can run.
    with single_instance(ROOT/"worker.lock") as acquired:
        if not acquired:
            if pilot:
                raise RuntimeError("Archive lock held")
            return
        if finish.exists():
            if finish.read_text(encoding="utf-8").strip()!="review":
                return
            finish.unlink()
        handler = RotatingFileHandler(root/"history.log",maxBytes=2000000,backupCount=2,encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        LOG.addHandler(handler)
        LOG.setLevel(logging.INFO)
        key = local_key() if quote=="USDC" else None
        LOG.info("Starting PID %s, %d readers, %s downloads",os.getpid(),THREADS,
                 "JWT" if key else "anonymous")
        try:
            with closing(sqlite3.connect(root/"index.sqlite3")) as db, connection() as c:
                inventory(db)
                worker = Worker(db,c,quote=quote,key=key)
                try:
                    state = pilot_usdc(worker) if pilot else worker.work()
                except Full as exc:
                    state = "limit"
                    export(db,worker.days,quote=quote)
                    worker.publish(state,str(exc),True)
                except Paused:
                    worker.publish("paused","Pozastaveno.",True)
                    return
                except Exception as exc:
                    worker.publish("retry",str(exc)[:220],True)
                    raise
                atomic(finish,state)
                LOG.info("Finished %s",state)
        except Exception:
            LOG.exception("Archive worker failed")
            raise


def scheduled_quote():
    # The existing scheduled archive command has no flags. Only opt in explicitly,
    # and keep both queues under the same lock and shared storage ceiling.
    selector = ROOT/"preferred_quote"
    if STOP.exists() and selector.is_file() and selector.read_text(encoding="ascii").strip()=="USDC":
        return "USDC"
    return "USDT"


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--quote",choices=("USDT","USDC"))
    parser.add_argument("--pilot",action="store_true")
    args = parser.parse_args()
    main(args.quote or scheduled_quote(),args.pilot)
