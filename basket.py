"""Run an independent eight-pair paper account. Only unsigned public market GETs."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import astuple
from functools import lru_cache
from http.client import HTTPException
import json
from pathlib import Path
import sqlite3
import time
import uuid

import market
import liquidity
import regime
from audit import HEADER, OUT, ledger
from bot import active_worker, set_worker
from engine import CAPITAL
from market import STEP, Bar, utc
from report import atomic, save_csv
from reversal import ASSETS, Portfolio, VERSION
from technicals import WINDOW, snapshot


@lru_cache(maxsize=24)
def overlay(closes):
    return [astuple(snapshot(closes[i-WINDOW:i])) for i in range(WINDOW,len(closes)+1)]


def seconds_to_poll(server_ms):
    """Align the next cycle to one second after a Binance minute boundary.

    Only used after a successful update. On failure the server retry delay wins.
    """
    return (60000-server_ms%60000+1000)/1000


def wait_for_poll(db,token,delay):
    deadline=time.monotonic()+delay
    while True:
        remaining=deadline-time.monotonic()
        if remaining<=0:
            return active_worker(db,token)
        time.sleep(min(1.,remaining))
        if not active_worker(db,token):
            return False


def fetch_series(asset, start, boundary):
    bars = []
    while start <= boundary:
        last = min(start+999*STEP, boundary)
        rows = market.get("klines", symbol=asset+"USDT", interval="15m",
                          startTime=start, endTime=last+STEP-1, limit=(last-start)//STEP+1)
        page = market.parse(rows, start)
        if page[-1].t > last:
            raise ValueError("Chybná odpověď trhu.")
        bars.extend(page)
        start = page[-1].t + STEP
    return bars


def update(db):
    db.execute("CREATE TABLE IF NOT EXISTS quotes(asset TEXT,t INTEGER,o REAL,h REAL,l REAL,c REAL,"
               "PRIMARY KEY(asset,t))")
    db.execute("CREATE TABLE IF NOT EXISTS witnessed(asset TEXT,due INTEGER,seen INTEGER,"
               "PRIMARY KEY(asset,due))")
    now = market.current_time()
    boundary = now // STEP * STEP
    row = db.execute("SELECT start,version FROM paper WHERE id=1").fetchone()
    if row and row[1] != VERSION:
        raise ValueError("Jiná verze účtu. Zvolte jinou databázi.")
    # Only bars that began after startup can create new signals.
    start = row[0] if row else boundary+STEP
    initial = start - (WINDOW+96)*STEP
    first,last = db.execute("SELECT min(t),max(t) FROM quotes").fetchone()
    missing = initial if first != initial else last+STEP
    if missing > boundary or boundary < start-STEP:
        raise ValueError("Čas trhu se vrátil zpět.")
    with ThreadPoolExecutor(max_workers=4) as pool:
        pages = list(pool.map(lambda a: fetch_series(a, missing, boundary), ASSETS))
    for bars in pages:
        if not bars or bars[0].t != missing or bars[-1].t != boundary:
            raise ValueError("Nekompletní sada cen.")
    observed = market.current_time()
    if observed//STEP != boundary//STEP:
        raise ValueError("Změna svíčky během stahování, opakuji v dalším cyklu.")
    with db:
        if not row:
            db.execute("INSERT INTO paper VALUES(1,?,?)", (start,VERSION))
        db.executemany("INSERT OR IGNORE INTO quotes VALUES (?,?,?,?,?,?)",
                       ((a,*astuple(b)) for a,page in zip(ASSETS,pages) for b in page[:-1]))
    history = [[Bar(*r) for r in db.execute(
        "SELECT t,o,h,l,c FROM quotes WHERE asset=? ORDER BY t",(a,))]+[page[-1]]
        for a,page in zip(ASSETS,pages)]
    if any(bars[0].t != initial for bars in history):
        raise ValueError("Chybí úvodní ceny.")
    book = Portfolio()
    for bars in zip(*history,strict=True):
        t = bars[0].t
        state = book.step(dict(zip(ASSETS,bars)),closed=t<boundary,enabled=t>=start)
    if state.pending and observed < state.due:
        with db:
            db.executemany("INSERT OR IGNORE INTO witnessed VALUES(?,?,?)",
                           [(a,state.due,observed) for a in state.pending])
    seen = {(a,t):s for a,t,s in db.execute("SELECT * FROM witnessed")}
    prices = [[a,b[-1].close,b[-2].close/b[-6].close-1,b[-2].close/b[-18].close-1,
               overlay(tuple(x.close for x in b[-(WINDOW+96):-1])),b[-1].low]
              for a,b in zip(ASSETS,history)]
    return book,state,prices,start,observed,seen


def publish(book,state,prices,start,observed,seen,folder=OUT,depth=None):
    folder.mkdir(exist_ok=True,parents=True)
    records = []
    for row,x in zip(ledger(book.trades),book.trades):
        t = seen.get((x.position.asset,x.position.entry))
        records.append([*row,utc(t) if t else "replay"])
    save_csv(folder/"paper.csv",HEADER+" observed_before_entry_utc",records)
    positions = [[p.asset,utc(p.entry),p.buy,p.qty,p.stop,utc(p.deadline),
                  "Předem" if (p.asset,p.entry) in seen else "Dopočet"] for p in state.positions]
    comparisons = {}
    for sub in ("research","earlier","control"):
        path = folder/sub/"summary.csv"
        if path.exists():
            with path.open(encoding="utf-8") as f:
                comparisons[sub] = {r["scenario"]:[float(r[k]) for k in
                                    ("return","dd","ex3","trades","active_days")]
                                    for r in csv.DictReader(f)}
    volume_tests = {}
    for sub in ("research","recent","earlier","control","new"):
        path = folder.parent/"flow"/sub/"summary.csv"
        if path.exists():
            with path.open(encoding="utf-8") as f:
                volume_tests[sub] = {r["scenario"]:[float(r[k]) for k in
                                     ("return","dd","ex3","trades","days")]
                                     for r in csv.DictReader(f)}
    data = dict(start=utc(start),time=utc(observed),ms=observed,version=VERSION,tests=comparisons,depth=depth,
                equity=state.equity,capital=CAPITAL,cash=state.cash,drawdown=book.dd,flowTests=volume_tests,
                prices=prices, positions=positions, trades=records[::-1],
                pending=state.pending, due=utc(state.due) if state.due else None,
                triggered=book.triggered, next=utc(state.t+STEP))
    template = Path(__file__).with_name("basket.html").read_text(encoding="utf-8-sig")
    atomic(folder/"paper.html", template.replace("__DATA__",json.dumps(data,allow_nan=False).replace("<",r"\u003c")))
    print(f"{utc(observed)} UTC | {VERSION} | {state.equity:.2f} USDT | "
          f"{len(positions)} pozic | {len(records)} uzavřeno | {folder/'paper.html'}",flush=True)


def main():
    parser = argparse.ArgumentParser(description="Simulace odrazů na osmi párech")
    parser.add_argument("cmd", choices=["once","run","stop"])
    args = parser.parse_args()
    with closing(market.connect(Path("data")/(VERSION+".sqlite3"))) as db:
        if args.cmd=="stop":
            set_worker(db,"")
            return
        token = uuid.uuid4().hex
        if args.cmd=="run":
            set_worker(db,token)
        while True:
            delay = 60
            try:
                result = update(db)
                OUT.mkdir(exist_ok=True,parents=True)
                try:
                    try:
                        daily=regime.today(db,result[1].t)
                    except (OSError,ValueError,TypeError,HTTPException) as error:
                        print("Denní režim nedostupný:",error,flush=True)
                        daily=None
                    try:
                        confirmed,ratios=regime.confirmed(db,result[1].t,daily)
                    except (OSError,ValueError,TypeError,HTTPException) as error:
                        print("Denní obrat nedostupný:",error,flush=True)
                        confirmed,ratios=None,{}
                    depth = liquidity.record(db,result,OUT,regime=daily,confirmed=confirmed,ratios=ratios)
                except (OSError,ValueError,HTTPException,sqlite3.Error,market.RateLimit):
                    publish(*result)
                    raise
                publish(*result,depth=depth)
                delay=seconds_to_poll(depth["observedMs"])
            except (OSError,ValueError,HTTPException,sqlite3.Error,market.RateLimit) as error:
                if args.cmd=="once":
                    raise
                print(error,flush=True)
                delay=getattr(error,"seconds",60)
            if args.cmd=="once":
                return
            if not wait_for_poll(db,token,delay):
                return


if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
