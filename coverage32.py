"""Reconcile local USDC files with the entire plan, independently of queue progress."""
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
import json
import sqlite3

from history24 import tasks
from history24_source import USDC_ROOT, USDC_OUT, target, weeks
from report import atomic, save_csv


def audit(db, days):
    rows = {(d,h,a,k):(size,mtime,ok) for d,h,a,k,size,mtime,ok in
            db.execute("select day,h,asset,kind,size,mtime,ok from items")}
    failures = {(d,h,a,k):reason for d,h,a,k,reason in db.execute("select * from failures")}
    gaps, incomplete, counts = [], set(), Counter()
    for key in tasks(days):
        d,h,a,k = key
        counts[k,"planned"] += 1
        issue = failures.get(key)
        if key not in rows:
            issue = issue or "not indexed"
        else:
            size,mtime,ok = rows[key]
            p = target(*key,quote="USDC")
            try:
                st = p.stat()
                if st.st_size != size or st.st_mtime_ns != mtime:
                    issue = "changed since verification"
                if k in ("agg","raw") and not p.with_suffix(".zip.CHECKSUM").is_file():
                    issue = "missing checksum"
            except FileNotFoundError:
                issue = "missing on disk"
        if issue is not None:
            gaps.append((d,h,a+"USDC",k,issue))
            incomplete.add(d)
        else:
            counts[k,"present"] += 1
            counts[k,"accepted"] += int(bool(ok))
    kinds = {k:{label:counts[k,label] for label in ("planned","present","accepted")}
             for k in ("raw","agg","trades","orderbook")}
    return dict(days=len(days),days_with_all_files=len(days)-len(incomplete),
                missing_or_changed=len(gaps),kinds=kinds),gaps


def main():
    days = sorted(d for block in weeks() for d in block)
    with closing(sqlite3.connect((USDC_ROOT/"index.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("begin")
        status,gaps = audit(db,days)
    status["checked_utc"] = datetime.now(timezone.utc).isoformat()
    USDC_OUT.mkdir(parents=True,exist_ok=True)
    save_csv(USDC_OUT/"missing32.csv","day hour_utc symbol dataset reason",gaps)
    payload = json.dumps(status,indent=2)
    atomic(USDC_OUT/"coverage32.json",payload)
    print(payload)
    return int(any(row["accepted"] != row["planned"] for row in status["kinds"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
