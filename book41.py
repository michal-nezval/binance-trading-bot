"""Use completed archive blocks only. Fixed-order diagnostics, never portfolio returns."""
from collections import defaultdict, Counter
from contextlib import closing
from functools import lru_cache
import json
from pathlib import Path
import sqlite3
from history24 import segments, weeks, connection, validate_book, target, lower_priority
from history24_source import USDC_ROOT
from intraday40 import PLAN, OUT, stamp, utc, circle, digest, atomic
from paired36 import snapshot, fill, DELAYS, FEE, PLAN as DEPTH
from verify40 import reconcile, read, check, save_csv

HERE = Path("reports/book41")
RULES = json.loads(Path("plan41.json").read_text())


def load_orders(db):
    check(digest(OUT/"trades.csv")==RULES["orders"],"Ledger changed")
    check(DELAYS==(0,1000,3000) and DEPTH["max_age_ms"]==3000 and FEE==PLAN["fee"],"Cost assumptions")
    blocks = {r[0] for r in db.execute("select start from completed")}
    days = [d for block in weeks() if block[0] in blocks for d in block]
    allowed = defaultdict(list)
    if days:
        for s in segments(db,sorted(days),require_raw=True):
            allowed[s.day,s.asset].append((s.start,s.stop))
    orders = []
    cash = PLAN["initial_cash"]
    reader = lru_cache(maxsize=8)(circle)
    for r in read("trades.csv"):
        if (r["quote"],r["scenario"])!=("USDC","normal"):
            continue
        day,a = r["entry"][:10],r["asset"]
        if day in days:
            minute,_ = reconcile(r,reader(a,day[:7]),cash)
            start = stamp(day)+(int(r["entry"][11:13])*60+int(r["entry"][14:]))*60000
            sale = stamp(day)+minute*60000
            valid = any(lo<=start<sale and sale+max(DELAYS)<hi for lo,hi in allowed[day,a])
            orders.append((r,start,sale,valid))
        cash += float(r["net"])
    reader.cache_clear()
    return days,orders


def key(t,a):
    when = utc(t)
    return when[:10],int(when[11:13]),a,"orderbook"


def levels(c,jobs):
    books = {}
    for job,(sha,times) in jobs.items():
        path = target(*job,quote="USDC")
        observed,ok,*_ = validate_book(c,job[:3],path,quote="USDC")
        check(ok and observed==sha,"Changed book")
        cutoffs = sorted(times)
        for i in range(0,len(cutoffs),12):
            for t,book in snapshot(c,path,cutoffs[i:i+12]).items():
                books[job[2],t] = book
    return books


def main():
    lower_priority()
    HERE.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect((USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("begin")
        days,orders = load_orders(db)
        jobs = {}
        for r,start,sale,valid in orders:
            if valid:
                for t in (start,sale):
                    job = key(t,r["asset"])
                    if job not in jobs:
                        sha, = db.execute("select digest from items where day=? and h=? and asset=? and kind=? and ok=1",job).fetchone()
                        jobs[job] = sha,set()
                    jobs[job][1].update(t+d for d in DELAYS)
    rows = []
    with connection() as c:
        previous = None
        for r,start,sale,valid in orders:
            a,day = r["asset"],r["entry"][:10]
            if day!=previous:
                books = levels(c,{k:v for k,v in jobs.items() if k[0]==day})
                previous = day
            budget,paid = float(r["budget"]),float(r["cost"])
            cases = [fill(budget,books[a,start+d],books[a,sale+d]) for d in DELAYS] if valid else []
            state = next((v["state"] for v in cases if v["state"]!="ok"),"ok" if valid else "gap")
            # Post-hoc attribution only. Realized minute size was unknown at decision time.
            equal = fill(paid,books[a,start],books[a,sale])["net"] if state=="ok" else None
            rows.append([a,utc(start),utc(sale),budget,paid,float(r["net"]),state,
                         *([v["net"] for v in cases] if state=="ok" else [None]*3),equal])
    selected = [r for r in rows if r[6]=="ok"]
    summary = dict(archive_days=len(days),orders=len(rows),states=Counter(r[6] for r in rows),
                   matched_days=len({r[1][:10] for r in selected}),matched=len(selected),
                   totals={k:sum(r[j] for r in selected) if selected else None for j,k in
                           [(3,"budget"),(4,"paid"),(5,"minute"),(7,"book"),(8,"book1s"),(9,"book3s"),
                            (10,"posthoc_same_spend")]})
    save_csv(HERE/"comparison.csv","asset buy first_sell budget paid net_minute state net_book net_1s net_3s posthoc_same_spend",rows)
    atomic(HERE/"summary.json",json.dumps(summary,indent=2))
    print(summary)


if __name__=="__main__":
    main()
