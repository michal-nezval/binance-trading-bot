"""Re-price account 31 at the same timestamps on observed USDC order books."""
from contextlib import closing
from pathlib import Path
from collections import defaultdict, Counter
import csv
import math
import json
import sqlite3
import numpy as np

from history24 import connection, validate_book, lower_priority, HOUR
from history24_source import EARLIEST, LAST, target, USDC_ROOT
from priority36 import PLAN, OUT, wanted, key
from windows33 import ledger, SOURCE
from fills33 import checked
from periodic27 import digest, utc, stamp, FEE, costs
from liquidity import sweep
from report import save_csv, atomic

DELAYS = tuple(PLAN["latencies_ms"])
MINUTE = 60000


def inventory():
    with closing(sqlite3.connect((USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("begin")
        known = {}
        for job in wanted():
            path = target(*job,quote="USDC")
            failure = db.execute("select reason from failures where day=? and h=? and asset=? and kind=?",job).fetchone()
            row = db.execute("select ok,digest,detail from items where day=? and h=? and asset=? and kind=?",job).fetchone()
            if failure or not row:
                known[job] = ("failed" if failure else "missing",None,failure[0] if failure else "")
            elif not row[0]:
                known[job] = ("excluded",row[1],row[2])
            elif not path.exists() or digest(path)!=row[1]:
                raise ValueError(f"Local file mismatch {path.name}")
            else:
                known[job] = ("ok",row[1],"")
    return known


def snapshot(c,path,cutoffs,*,mode="snapshot"):
    """Reconstruct only from updates received by each cutoff, in file order."""
    bounds = sorted(set(cutoffs))
    if mode not in ("snapshot","updates") or not bounds or len(bounds)>12 or any(type(t)!=int for t in bounds):
        raise ValueError("Invalid cutoff list")
    cases = " ".join(f"when received_time<={t*1000000} then {i}" for i,t in enumerate(bounds))
    rows = c.execute(f"""with deltas as (
        select case when event_type='snapshot' then -1 {cases} end as part,
          side, price::double px,quantity::double qty,file_row_number pos,
          received_time rx,event_time ts
        from read_parquet(?,file_row_number=true) where received_time<=?)
        select part,side,px,arg_max(qty,pos),max(rx),arg_max(ts,pos),max(pos),max(qty)
        from deltas group by part,side,px""",[str(path),bounds[-1]*1000000]).fetchall()
    parts = defaultdict(list)
    for k,*r in rows:
        parts[k].append(r)
    sides = {"bid":{},"ask":{}}
    last = -1
    floor,ceiling = math.inf,0.
    result = {}
    for i in range(-1,len(bounds)):
        if i==-1 and mode=="updates":
            continue
        for side,px,qty,arrival,event,pos,peak in parts[i]:
            if mode=="updates" and peak>0:
                if side=="bid":
                    ceiling = max(ceiling,px)
                else:
                    floor = min(floor,px)
            if pos>last:
                last,rx,ts = pos,arrival,event
            if qty>0:
                sides[side][px] = qty
            else:
                sides[side].pop(px,None)
        if i==-1:
            floor,ceiling = min(sides["bid"]),max(sides["ask"])
            continue
        at = bounds[i]
        if last<0:
            result[at] = dict(state="no_updates")
            continue
        if rx>at*1000000:
            raise ValueError("Future quote")
        bids = sorted(((p,q) for p,q in sides["bid"].items() if p>=floor),reverse=True)
        asks = sorted((p,q) for p,q in sides["ask"].items() if p<=ceiling)
        if not bids or not asks:
            result[at] = dict(state="unsupported")
        elif bids[0][0]>=asks[0][0]:
            result[at] = dict(state="invalid")
        elif ts is None or not 0<=at-ts<=PLAN["max_age_ms"]:
            result[at] = dict(state="stale")
        else:
            bid,ask = bids[0][0],asks[0][0]
            mid = (bid+ask)/2
            result[at] = dict(state="ok",bids=bids,asks=asks,mid=mid,floor=floor,ceiling=ceiling,spread=10000*(ask-bid)/mid,
                              age=at-ts,receipt_age=at-rx/1e6)
    return result


def fill(budget,entry,sale):
    if not 0<budget<math.inf:
        raise ValueError("Invalid budget")
    if entry["state"]!="ok" or sale["state"]!="ok":
        return dict(state=entry["state"] if entry["state"]!="ok" else sale["state"])
    qty,notional = sweep(entry["asks"],budget/(1+FEE),True)
    if not math.isclose(notional*(1+FEE),budget,abs_tol=1e-8):
        return dict(state="partial_buy")
    sold,received = sweep(sale["bids"],qty,False)
    if not math.isclose(qty,sold,rel_tol=1e-10):
        return dict(state="partial_sale")
    entry_px = notional/qty
    exit_px = received/qty
    net = received*(1-FEE)-budget
    mid_net = budget*(sale["mid"]/entry["mid"]-1)
    fee_only = budget*(sale["mid"]/entry["mid"]*(1-FEE)/(1+FEE)-1)
    friction = 1e4*((entry_px/entry["mid"])*(sale["mid"]/exit_px)*(1+FEE)/(1-FEE)-1)
    if min(friction,fee_only-net,mid_net-fee_only)<-1e-8:
        raise ValueError("Inconsistent costs")
    return dict(state="ok",qty=qty,entry_px=entry_px,exit_px=exit_px,entry_mid=entry["mid"],
        exit_mid=sale["mid"],entry_spread_bp=entry["spread"],exit_spread_bp=sale["spread"],
        entry_age_ms=entry["age"],exit_age_ms=sale["age"],required_bp=friction,
        gross_mid=mid_net,fee_effect=mid_net-fee_only,depth_effect=fee_only-net,net=net)


def requests(rows):
    jobs = defaultdict(list)
    for row in rows:
        for side in ("start","end"):
            job = key(row,side)
            if EARLIEST.isoformat()<=job[0]<=LAST.isoformat():
                jobs[job].append(int(row[side+"_ms"])+PLAN["delay_ms"])
    return jobs


def recoverable(info):
    return (info["snapshots"]==0 and info["updates"]>0 and not info.get("excluded_due_to_trade_gap")
            and all(info[k]==0 for k in ("invalid","reversed","breaks")))


def collect(rows,known,*,supplement=False):
    books = {}
    jobs = requests(rows)
    with connection() as c:
        for i,(job,times) in enumerate(jobs.items()):
            state = known.get(job,("outside",))[0]
            updates = supplement and state=="excluded" and recoverable(json.loads(known[job][2]))
            if updates:
                state="ok"
            if job[1]==0 and any(known.get((*job[:3],k),("",))[0]!="ok" for k in ("agg","trades")):
                if state=="ok":
                    state="unverified_midnight"
            if state!="ok":
                books[job] = {(t+d):dict(state=state) for t in times for d in DELAYS}
                continue
            path = target(*job,quote="USDC")
            sha,ok,info,*_ = validate_book(c,job[:3],path,quote="USDC")
            if not (ok or (updates and recoverable(info))) or sha!=known[job][1]:
                raise ValueError("Revalidation failed")
            books[job] = snapshot(c,path,[t+d for t in times for d in DELAYS],
                                  mode="updates" if updates else "snapshot")
            if (i+1)%40==0:
                print("Verified",i+1,len(jobs),flush=True)
    return books


def evaluate(rows,books):
    result = []
    for r in rows:
        s,e = int(r["start_ms"]),int(r["end_ms"])
        cost = float(r["cost"])
        for side,k,px in (("start",s,"entry_px"),("end",e,"exit_px")):
            _,op = checked(r["asset"],k)
            if op!=float(r[px]):
                raise ValueError("Underlying price mismatch")
        buy,sell = costs(.0005)
        old = float(r["net"])
        if not math.isclose(cost*(float(r["exit_px"])*sell/(float(r["entry_px"])*buy)-1),old,abs_tol=1e-7):
            raise ValueError("Control mismatch")
        batch = []
        for d in DELAYS:
            sides = [books.get(key(r,k),{}).get(t+PLAN["delay_ms"]+d,dict(state="outside"))
                     for k,t in (("start",s),("end",e))]
            trade = fill(cost,*sides)
            batch.append(dict(entry=utc(s),exit=utc(e),asset=r["asset"],reason=r["reason"],
                budget=cost,old_net=old,latency_ms=d,entry_state=sides[0]["state"],
                exit_state=sides[1]["state"],**trade))
        complete = all(x["state"]=="ok" for x in batch)
        for row in batch:
            row["matched"] = int(complete)
            if complete:
                row["vs_original"] = row["net"]-old
                row["vs_zero"] = row["net"]-batch[0]["net"]
            result.append(row)
    return result


def summarize(data):
    stats = []
    for d in DELAYS:
        sample = [r for r in data if r["latency_ms"]==d and r["matched"]]
        if not sample:
            raise ValueError("No complete trades")
        for name,group in [("all",sample)]+[(s,[r for r in sample if r["entry"].startswith(s)])
                                               for s in ("2025","2026")]:
            if not group:
                continue
            def total(k):
                return math.fsum(r[k] for r in group)
            if not math.isclose(total("gross_mid")-total("fee_effect")-total("depth_effect"),
                                total("net"),abs_tol=1e-7):
                raise ValueError("Cost decomposition failed")
            frictions = [r["required_bp"] for r in group]
            stats.append([d,name,len(group),len({r["entry"][:10] for r in group}),
                *[total(k) for k in ("budget","old_net","gross_mid","fee_effect","depth_effect",
                                     "net","vs_original","vs_zero")],
                float(np.median(frictions)),float(np.quantile(frictions,.95))])
    return stats


def main(*,supplement=False):
    lower_priority()
    if PLAN["fee"]!=FEE or DELAYS[0]!=0 or PLAN["delay_ms"]!=MINUTE:
        raise ValueError("Unexpected settings")
    known = inventory()
    if any(v[0]=="missing" for v in known.values()):
        raise ValueError("Priority downloads still incomplete")
    out = OUT if not supplement else Path("reports/paired37")
    out.mkdir(exist_ok=True,parents=True)
    rows = ledger("USDC")
    data = evaluate(rows,collect(rows,known,supplement=supplement))
    for r in data:
        for field in ("entry","exit"):
            when = r[field]
            job = (when[:10],int(when[11:13]),r["asset"],"orderbook")
            status = known.get(job,("outside",))[0]
            r[field+"_source"] = ("snapshot" if status=="ok" else "updates" if
                supplement and status=="excluded" and recoverable(json.loads(known[job][2])) else status)
    stats = summarize(data)
    columns = list(dict.fromkeys(k for r in data for k in r))
    save_csv(out/"orders.csv"," ".join(columns),[[r.get(k) for k in columns] for r in data])
    save_csv(out/"files.csv","day hour asset source state digest notes",[[*k,*v] for k,v in known.items()])
    save_csv(out/"summary.csv","delay_ms period trades days turnover old_net gross_mid fee_effect depth_effect net delta latency_effect median_required_bp p95_required_bp",stats)
    coverage = Counter("complete" if r["matched"] else r["state"] if r["state"]!="ok" else "other_delay"
                       for r in data if r["latency_ms"]==0)
    atomic(out/"manifest.json",json.dumps(dict(plan=PLAN,supplement=supplement,coverage=coverage,files=Counter(v[0] for v in known.values()),
        sources={s:digest(Path(s)) for s in ("paired36.py","priority36.py","history24.py","quality24_check.py",
            "liquidity.py","fills33.py","windows33.py","plan36.json")}),indent=2))
    print(coverage,stats,sep="\n")


if __name__=="__main__":
    main()
