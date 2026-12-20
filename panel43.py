"""Reconstruct past USDC decision books and delayed fills independently of trading signals."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
from collections import defaultdict
from pathlib import Path
import sqlite3
import json
import math
import numpy as np
from history24 import connection, segments, weeks, lower_priority, HOUR, target
from history24_source import USDC_ROOT
from paired36 import snapshot, PLAN as DEPTH, FEE, digest
from intraday40 import DAY, TICKET, ASSETS, PLAN, stamp, rates, atomic
from liquidity import sweep
from report import save_csv

OUT = Path("reports/panel43")
STEP = 900000
PAST = (-30000,-1)
DELAY = 60000
SPEC = json.loads(Path("plan43.json").read_text())


def inventory():
    with closing(sqlite3.connect((USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("begin")
        blocks = {r[0] for r in db.execute("select start from completed")}
        days = sorted(d for block in weeks() if block[0] in blocks for d in block)
        if not days:
            raise ValueError("No complete blocks")
        windows = list(segments(db,days,require_raw=True))
        hashes = {(d,h,a):sha for d,h,a,sha in db.execute(
            "select day,h,asset,digest from items where kind='orderbook' and ok=1")}
    tasks = defaultdict(list)
    for s in windows:
        for start in range(s.start,s.stop,HOUR):
            job = (s.day,(start-stamp(s.day))//HOUR,s.asset)
            tasks[s.day,s.asset].append((job,hashes[job],start,s.start,s.stop))
    return days,tasks


def sample(book):
    if book["state"]!="ok":
        return dict(state=book["state"])
    mid = book["mid"]
    bids,asks = book["bids"],book["asks"]
    buy_qty,paid = sweep(asks,TICKET/(1+FEE),True)
    sold,received = sweep(bids,buy_qty,False)
    if (not math.isclose(paid*(1+FEE),TICKET,abs_tol=1e-8) or
            not math.isclose(sold,buy_qty,rel_tol=1e-10)):
        return dict(state="partial")
    cost = 1e4*(TICKET/(received*(1-FEE))-1)
    # Outside the original snapshot extent, depth is unknown even if updated prices exist.
    bounded = book["floor"]<=mid*.999 and book["ceiling"]>=mid*1.001
    sizes = [sum(p*q for p,q in levels if abs(p/mid-1)<=.001) for levels in (bids,asks)]
    imbalance = (sizes[0]-sizes[1])/sum(sizes) if bounded and sum(sizes)>0 else None
    return dict(state="ok",mid=mid,spread=book["spread"],age=book["age"],cost=cost,
                bid10=sizes[0] if bounded else None,ask10=sizes[1] if bounded else None,
                imbalance=imbalance,qty=buy_qty,bids=bids)


def history(now,prior):
    state = now["state"]
    values = [now.get(k) for k in ("age","mid","spread","cost","bid10","ask10","imbalance")]
    recent = [None]*3
    if state=="ok" and prior["state"]=="ok":
        recent = [1e4*(now["mid"]/prior["mid"]-1),now["spread"]-prior["spread"],
                  now["imbalance"]-prior["imbalance"] if None not in (now["imbalance"],prior["imbalance"]) else None]
    return [state,prior["state"],*values,*recent]


def outcome(entry,end):
    result = [entry["state"],end["state"],entry.get("cost"),None,None]
    if entry["state"]==end["state"]=="ok":
        sold,value = sweep(end["bids"],entry["qty"],False)
        if math.isclose(sold,entry["qty"],rel_tol=1e-10):
            result[-2:] = [1e4*(end["mid"]/entry["mid"]-1),1e4*(value*(1-FEE)/TICKET-1)]
        else:
            result[1] = "partial_exit"
    return result


def extract(batch):
    rows = []
    with connection() as c:
        c.execute("set threads=1")
        for (day,a),jobs in batch:
            observations = {}
            for job,sha,start,lo,hi in jobs:
                path = target(*job,"orderbook",quote="USDC")
                if digest(path)!=sha:
                    raise ValueError("Input changed "+path.name)
                cutoffs = [t+offset for t in range(start,start+HOUR,STEP)
                           for offset in (DELAY,STEP+PAST[0],STEP+PAST[1])]
                snaps = snapshot(c,path,cutoffs)
                for t,book in snaps.items():
                    if book["state"]=="ok" and book["receipt_age"]<0:
                        raise ValueError("Lookahead")
                    observations[t] = (lo,hi,sample(book))
            for t in range(stamp(day),stamp(day)+DAY,STEP):
                def at(delay):
                    point = observations.get(t+delay)
                    if point and point[0]<=t+PAST[0] and t<point[1]:
                        return point[2]
                    return dict(state="gap")
                rows.append(([day,a,t],history(at(PAST[1]),at(PAST[0])),outcome(at(DELAY),at(DELAY+STEP))))
    return rows


def summary(rows):
    matched = [(p[5],y[2]) for _,p,y in rows if p[0]==y[0]=="ok"]
    retained = [y[-2:] for _,p,y in rows if p[0]=="ok" and y[-1] is not None]
    _,_,buy,sell = rates("normal")
    fixed = 1e4*(buy/sell-1)
    result = dict(total=len(rows),history=sum(p[0]=="ok" for _,p,_ in rows),
                  dynamics=sum(p[-1] is not None for _,p,_ in rows),
                  paired=len(matched),returns=len(retained),constant_bp=fixed)
    if matched:
        x,y = np.array(matched).T
        result.update(cost_bp=float(y.mean()),median_bp=float(np.median(y)),p95_bp=float(np.quantile(y,.95)),
                      constant_mae=float(np.abs(y-fixed).mean()),book_mae=float(np.abs(y-x).mean()))
    if retained:
        g,n = np.array(retained).T
        result.update(gross_bp=float(g.mean()),net_bp=float(n.mean()))
    return result


def main():
    lower_priority()
    if FEE!=PLAN["fee"] or FEE!=.001 or DEPTH["max_age_ms"]!=3000 or TICKET!=125:
        raise ValueError("Changed cost assumptions")
    days,tasks = inventory()
    OUT.mkdir(exist_ok=True,parents=True)
    jobs = [((day,a),tasks[day,a]) for day in days for a in ASSETS]
    rows = []
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        for data in pool.map(extract,[[job] for job in jobs]):
            rows.extend(data)
            if len(rows)%(96*len(ASSETS))==0:
                print(data[-1][0][0],len(rows),flush=True)
    if len(rows)!=96*len(ASSETS)*len(days):
        raise ValueError("Incomplete panel")
    save_csv(OUT/"features.csv","day asset t state earlier_state age_ms mid spread_bp cost_bp bid10 ask10 imbalance return30_bp spread_change_bp imbalance_change",
             [k+p for k,p,y in rows])
    save_csv(OUT/"outcomes.csv","day asset t entry_state exit_state cost60_bp gross15_bp net15_bp",
             [k+y for k,p,y in rows])
    report = dict(plan=SPEC,days=days,all=summary(rows),by_asset={
        a:summary([r for r in rows if r[0][1]==a]) for a in ASSETS},
        hashes={f:digest(Path(f)) for f in ("panel43.py","plan43.json","paired36.py","history24.py","liquidity.py")},
        features=digest(OUT/"features.csv"),outcomes=digest(OUT/"outcomes.csv"))
    atomic(OUT/"summary.json",json.dumps(report,indent=2))
    print(report["all"])


if __name__=="__main__":
    main()
