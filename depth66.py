"""Reprice fixed model 65 decisions on snapshots and, separately, supported updates."""
from contextlib import closing
from collections import defaultdict
from pathlib import Path
import json
import sqlite3
from priority66 import (SPEC,OUT,USDC_ROOT,ledger,key,allowed,wanted,check,compare,PLAN,digest,utc)
from paired36 import (connection,snapshot,recoverable,fill,validate_book,target,FEE,save_csv,atomic,
                      lower_priority)

OFFSETS = SPEC["offsets_ms"]
FIELDS = ("entry_px","exit_px","entry_spread_bp","exit_spread_bp","entry_age_ms","exit_age_ms",
          "gross_mid","fee_effect","depth_effect","net")


def inventory(rows):
    observed = {}
    with closing(sqlite3.connect((USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("begin")
        for job in wanted(rows):
            entry = db.execute("select ok,digest,detail from items where day=? and h=? and asset=? and kind=?",job).fetchone()
            failed = db.execute("select 1 from failures where day=? and h=? and asset=? and kind=?",job).fetchone()
            if not entry or failed:
                observed[job] = ("missing","",{})
                continue
            ok,sha,detail = entry
            path = target(*job,quote="USDC")
            check(digest(path)==sha,"Archive file mismatch")
            observed[job] = ("ok" if ok else "excluded",sha,json.loads(detail))
    return observed


def collect(rows,known):
    jobs = defaultdict(set)
    for r in rows:
        for side in ("start","end"):
            job = key(r,side)
            if allowed(job):
                jobs[job].update(r[side]+d for d in OFFSETS)
    cache,files = {},[]
    with connection() as c:
        for job,times in sorted(jobs.items()):
            state,sha,info = known[job]
            mode = "missing"
            if sha:
                path = target(*job,quote="USDC")
                verified,ok,details,*_ = validate_book(c,job[:3],path,quote="USDC")
                check(sha==verified,"Changed archive")
                mode = "snapshot" if ok and state=="ok" else "excluded"
                if state=="excluded" and recoverable(info) and recoverable(details):
                    mode = "updates"
                if job[1]==0 and any(known[(*job[:3],k)][0]!="ok" for k in ("agg","trades")):
                    mode = "unverified_midnight"
            books = {}
            if mode in ("snapshot","updates"):
                books = snapshot(c,path,sorted(times),mode=mode)
            for t in times:
                b = books.get(t,dict(state=mode))
                if b["state"]=="ok" and not 0<=b["receipt_age"]<=3000:
                    b = dict(state="stale")
                cache[job,t] = mode,b
            files.append([*job,mode,sha,*[info.get(k) for k in ("snapshots","updates","breaks","invalid","reversed")]])
    save_csv(OUT/"inventory.csv","day hour asset kind mode sha snapshots updates breaks invalid reversed",files)
    return cache


def price(r,cache,offset,budget,supplement):
    modes,legs = [],[]
    for side in ("start","end"):
        job = key(r,side)
        if not allowed(job):
            return "outside",{}
        mode,book = cache[job,r[side]+offset]
        if mode not in ("snapshot","updates"):
            return mode,{}
        if not supplement and mode!="snapshot":
            return "no_snapshot",{}
        if book["state"]!="ok":
            return side+"_"+book["state"],{}
        modes.append(mode)
        legs.append(book)
    result = fill(budget,*legs)
    return result["state"],result


def evaluate(rows,cache):
    details,stats = [],[]
    for scenario in PLAN["scenarios"]:
        subset = [r for r in rows if r["scenario"]==scenario]
        for supplement in (False,True):
            for amount in ("cost","budget"):
                prefix = [scenario,"with_updates" if supplement else "snapshot",amount]
                matched = []
                for r in subset:
                    budget = float(r[amount])
                    cases = [price(r,cache,d,budget,supplement) for d in OFFSETS]
                    common = all(state=="ok" for state,_ in cases)
                    for d,(state,f) in zip(OFFSETS,cases):
                        details.append([*prefix,r["decision"],r["asset"],utc(r["start"]),utc(r["end"]),d,budget,
                            state,int(common),r["net"],*[f.get(k) for k in FIELDS]])
                    if common:
                        matched.append((float(r["net"]),cases))
                for i,d in enumerate(OFFSETS):
                    stats.append([*prefix,d,len(subset),sum(allowed(key(r,"start")) for r in subset),len(matched),
                        sum(v for v,_ in matched) if matched else None,
                        sum(cases[i][1]["net"] for _,cases in matched) if matched else None])
    prefix = "scenario source size "
    save_csv(OUT/"orders.csv",prefix+"decision asset buy sell offset_ms amount state common original_net "+" ".join(FIELDS),details)
    save_csv(OUT/"comparison.csv",prefix+"offset_ms trades in_archive matched original_net book_net",stats)
    print(stats[:12])


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    compare(FEE,PLAN["fee"])
    rows = ledger()
    known = inventory(rows)
    cache = collect(rows,known)
    evaluate(rows,cache)
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,inventory=digest(OUT/"inventory.csv"),
        orders=digest(OUT/"orders.csv"),sources={p:digest(Path(p)) for p in
        ("priority66.py","depth66.py","paired36.py","liquidity.py","replay65.py")}),indent=2))


if __name__=="__main__":
    main()
