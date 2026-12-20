"""Reproduce L2 fills on fixed minute signals. Offline, no connection to live ledgers."""
import argparse
from bisect import bisect_left, bisect_right
from collections import defaultdict, deque
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
from io import TextIOWrapper
from pathlib import Path
from zipfile import ZipFile
import csv
import json
import math
import sqlite3
import numpy as np

from history24 import HOUR, ROOT, connection, segments
from history24_source import target
from market import stamp, utc
from mass24_minutes import CACHE, COLUMNS, ASSETS, lower_priority
from paper24 import Observation
from report import atomic, save_csv
from support25 import History
from ws_paper import DAY, MIN, CAPITAL
from ws_replay import stream

OUT = Path("reports/regime26/books")
VERSION = "v2"
CHECK = 5*MIN
PILOT = ("ADA","LINK","DOGE")
FIELDS = ("day asset signal status support pressure flow entry cost "
          "checkpoint pressure5 flow5 weak exit early_exit net early_net reason "
          "entry_price bid5 quote_ms received_ms spread_bps log_depth depth_change "
          "pressure_change pressure_mean pressure_std spread_change").split()
SOURCES = ("book26.py","ws_paper.py","ws_replay.py","paper24.py","support25.py",
           "history24.py","mass24_minutes.py","liquidity.py")


def sources():
    return {f:sha256(Path(__file__).with_name(f).read_bytes()).hexdigest() for f in SOURCES}


def verified(path, digest):
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Archive changed: {path}")
    return path


def books(c, day, asset, hour, digest):
    path = verified(target(day,hour,asset,"orderbook"),digest)
    stop = stamp(day)+(hour+1)*HOUR
    pair = asset+"USDT"
    def rows():
        result = c.execute("""select 'binance',symbol,event_time*1000,received_time//1000,
            if(event_type='snapshot','true','false'),side,price::double,quantity::double
            from read_parquet(?,file_row_number=true) order by file_row_number""",[str(path)])
        while chunk := result.fetchmany(8192):
            yield from chunk
        yield ["",pair,0,stop*1000,"false","","",""]
    for r in stream(rows(),pair,stop,support=True):
        if r["type"]=="book":
            # Sequence in stream() is local to the hourly snapshot. Use the monotone
            # sampled exchange time across verified hourly boundaries.
            r["id"]=r["t"]
        yield r


class Flow:
    def __init__(self, path):
        self.times, self.values = [], []
        with ZipFile(path) as z, z.open(path.stem+".csv") as src:
            for _,p,q,_,_,ts,maker,_ in csv.reader(TextIOWrapper(src,encoding="ascii")):
                t = int(ts)
                if maker not in ("True","False") or (self.times and t<self.times[-1]):
                    raise ValueError("Invalid aggregate trade")
                self.times.append(t)
                self.values.append((float(p)*float(q),float(p),maker=="True"))

    def at(self, t, history=None):
        # Conservative three-second publication delay. Binance archive in microseconds.
        lo = bisect_left(self.times,(t-63000)*1000)
        hi = bisect_right(self.times,(t-3000)*1000)
        buy = sell = 0.
        if history is not None:
            history.sales.clear()
        for i in range(lo,hi):
            amount,p,is_sell = self.values[i]
            if is_sell:
                sell += amount
                if history is not None:
                    history.sales.append((self.times[i],amount,p))
            else:
                buy += amount
        return buy/(buy+sell) if buy+sell else None


def pressure(r):
    total = r["buyers"]+r["sellers"]
    return r["buyers"]/total if total else None


def dynamics(history):
    """Only snapshots already processed at the decision, no fill or exit data."""
    last = history[-1]
    def spread(r):
        return 20000*(r["ask"]-r["bid"])/(r["ask"]+r["bid"])
    def depth(r):
        return math.log1p(r["buyers"]+r["sellers"])
    out = dict(quote_ms=last["t"],received_ms=last["received"],
               spread_bps=spread(last),log_depth=depth(last))
    window = [r for r in history if r["t"] >= last["t"]-30000]
    if len(window)<20 or last["t"]-window[0]["t"]<27000:
        return out
    ratios = [pressure(r) for r in window]
    if None in ratios:
        return out
    avg = math.fsum(ratios)/len(ratios)
    out.update(depth_change=depth(last)-depth(window[0]),
               pressure_change=ratios[-1]-ratios[0],pressure_mean=avg,
               pressure_std=math.sqrt(math.fsum((v-avg)**2 for v in ratios)/len(ratios)),
               spread_change=spread(last)-spread(window[0]))
    return out


def weak(pos, r, initial, current, buyers):
    return (None not in (initial,current,buyers) and r["bid"]<pos["price"]
            and current<min(.5,initial) and buyers<.5)


class Pair:
    def __init__(self, row, r, flow, history):
        self.row = row
        self.base = Observation(row["signal"],r,r["received"])
        self.early = None
        buy = flow.at(r["t"],history)
        support = history.inspect(r["t"])[0]["state"]
        row.update(pressure=pressure(r),flow=buy,support=support,weak=0)

    def advance(self, r, flow):
        obs = self.base
        if obs.status not in ("done","skip"):
            obs.advance(r,r["received"])
        if obs.status=="skip":
            self.row.update(status="skip")
            return True
        pos = obs.state["pos"]
        if pos:
            self.row.update(entry=pos["entry"],cost=pos["cost"],entry_price=pos["price"])
        if self.early:
            if self.early.status!="done":
                self.early.advance(r,r["received"])
        elif pos and not pos.get("exit") and r["t"]-pos["entry"]>=CHECK:
            current, buyers = pressure(r), flow.at(r["t"])
            self.row.update(checkpoint=r["t"],bid5=r["bid"],pressure5=current,flow5=buyers,
                            weak=int(weak(pos,r,self.row["pressure"],current,buyers)))
            self.early = deepcopy(obs)
            self.early.state["pos"].update(exit=r["t"],sell_after=r["received"]+1000,
                                          last_id=r["id"],reason="5min")
        if obs.status=="done" and (not self.early or self.early.status=="done"):
            early = self.early or obs
            self.row.update(status="done",exit=obs.events[-1]["t"],early_exit=early.events[-1]["t"],
                            net=obs.state["cash"]-CAPITAL,early_net=early.state["cash"]-CAPITAL,
                            reason=obs.events[-1]["reason"])
            return True
        return False


def simulate(rows, events, flow):
    pending = deque(rows)
    active = []
    history = History()
    recent = deque(maxlen=32)
    last = received = None
    for r in events:
        t = r["t"]
        if r["type"]!="book" or (last is not None and
                (t-last>5000 or r["received"]-received>5000 or r["received"]<received)):
            for pair in active:
                pair.row["status"]="gap"
            active.clear()
            history = History()
            recent.clear()
            last = None
            if r["type"]!="book":
                continue
        if last is not None and t//1000 <= last//1000:
            continue
        last, received = t, r["received"]
        history.book(t,r["support_bids"])
        recent.append(r)
        active = [p for p in active if not p.advance(r,flow)]
        while pending and pending[0]["signal"]<=min(t,received):
            row = pending.popleft()
            if max(t,received)-row["signal"]>5000:
                row["status"]="late"
                continue
            row.update(dynamics(recent))
            active.append(Pair(row,r,flow,history))
        if not active and not pending:
            break
    for pair in active:
        pair.row["status"]="incomplete"
    for row in pending:
        row["status"]="missing"


def fingerprint(job, code):
    return sha256(repr((VERSION,code,job)).encode()).hexdigest()


def worker(job):
    day,asset,signals,windows,hashes = job
    key = fingerprint(job,sources())
    cache = OUT/"cache"/f"{day}-{asset}.json"
    if cache.exists():
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if saved["key"]==key:
            return saved["rows"]
    rows = [dict(day=day,asset=asset,signal=s,status="outside") for s in signals]
    flow = None
    with closing(connection()) as c:
        c.execute("set threads=1")
        for window in windows:
            selected = [r for r in rows if window.earliest<=r["signal"]<window.cutoff]
            if not selected:
                continue
            if flow is None:
                flow = Flow(verified(target(day,0,asset,"agg"),hashes["agg",0]))
            hours = set()
            for row in selected:
                first = (row["signal"]-MIN-stamp(day))//HOUR
                end = (row["signal"]+65*MIN-stamp(day))//HOUR
                hours.update(range(first,end+1))
            def events():
                for h in sorted(hours):
                    yield from books(c,day,asset,h,hashes["orderbook",h])
            simulate(selected,events(),flow)
            for row in selected:
                if row["status"]=="done" and not window.permits(row["signal"],max(row["exit"],row["early_exit"])):
                    raise ValueError("Trade crossed audited boundary")
    atomic(cache,json.dumps(dict(key=key,rows=rows),allow_nan=False))
    return rows


def jobs(start, end, assets):
    days = [utc(t)[:10] for t in range(stamp(start),stamp(end),DAY)]
    if not days:
        raise ValueError("Empty interval")
    signals, windows, hashes = defaultdict(list), defaultdict(list), defaultdict(dict)
    with open("reports/flow25/lead/differences.csv", encoding="utf-8") as file:
        disputed = {row["time_utc"][:10] for row in csv.DictReader(file)}
    for month in sorted({d[:7] for d in days}):
        with np.load(CACHE/(month+".npz"),allow_pickle=False) as f:
            if tuple(f["columns"])!=COLUMNS:
                raise ValueError("Unexpected minute cache")
            for t,a in f["rows"][:,:2]:
                day,asset = utc(t)[:10],ASSETS[int(a)]
                if start<=day<end and asset in assets and day not in disputed:
                    signals[day,asset].append(int(t))
    with closing(sqlite3.connect(f"file:{ROOT.as_posix()}/index.sqlite3?mode=ro",uri=True)) as db:
        db.execute("begin")
        for window in segments(db,days):
            windows[window.day,window.asset].append(window)
        for d,a,k,h,digest in db.execute("""select day,asset,kind,h,digest from items
                where day>=? and day<? and ok=1 order by day,asset,kind,h""",(start,end)):
            hashes[d,a][k,h] = digest
    return [(d,a,ts,windows[d,a],hashes[d,a]) for (d,a),ts in sorted(signals.items())]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start",default="2026-11-01")
    parser.add_argument("--end",default="2026-11-22",help="UTC date, exclusive")
    parser.add_argument("--assets",nargs="+",choices=ASSETS,default=PILOT)
    parser.add_argument("--workers",type=int,choices=(1,2,3),default=3)
    args = parser.parse_args()
    if len(set(args.assets))!=len(args.assets):
        parser.error("Duplicate assets")
    code = sources()
    tasks = jobs(args.start,args.end,args.assets)
    if not tasks:
        raise ValueError("No matching minute signals")
    (OUT/"cache").mkdir(parents=True,exist_ok=True)
    print(len(tasks),"sessions",sum(len(job[2]) for job in tasks),"signals",flush=True)
    rows = []
    with ProcessPoolExecutor(args.workers,initializer=lower_priority) as pool:
        for i,batch in enumerate(pool.map(worker,tasks),1):
            rows.extend(batch)
            if i%5==0:
                print(i,len(rows),flush=True)
    rows.sort(key=lambda r:(r["signal"],ASSETS.index(r["asset"])))
    name = f"{VERSION}-{args.start}-{args.end}-" + "-".join(args.assets)
    if code != sources():
        raise ValueError("Source changed during replay")
    save_csv(OUT/(name+".csv")," ".join(FIELDS),([r.get(k) for k in FIELDS] for r in rows))
    inputs = {f"{j[0]}-{j[1]}":fingerprint(j,code) for j in tasks}
    atomic(OUT/(name+".inputs.json"),json.dumps(dict(start=args.start,end_exclusive=args.end,
           assets=args.assets,sources=code,sessions=inputs,
           data_sha256=sha256((OUT/(name+".csv")).read_bytes()).hexdigest()),indent=2))
    print(name,len(rows),flush=True)


if __name__=="__main__":
    main()
