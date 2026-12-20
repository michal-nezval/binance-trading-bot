"""Use the existing bounded priority queue for missing USDC hours of 81."""
from pathlib import Path
import json
from priority66 import read,digest,check,stamp,minute,fetch,key,allowed
from depth66 import inventory

OUT = Path("reports/depth84")
SPEC = json.loads(Path("plan84.json").read_text())


def ledger():
    source = Path("reports/prints81")
    check(digest(source/"trades.csv")==SPEC["ledger"],"Changed ledger")
    rows = []
    for r in read("trades.csv",source):
        if (r["scenario"],r["arm"])!=("normal","single"):
            continue
        day = stamp(r["decision"][:10])
        at = day+minute(r["decision"])*60000
        start = day+minute(r["entry"])*60000
        end = day+int(r["sale_minute"])*60000
        check(at+60000==start<end<=day+minute(r["last_attempt"])*60000,"Timing mismatch")
        rows.append(dict(r,at=at,start=start,end=end))
    return rows


def known(rows):
    contexts = [dict(r,start=r["at"]+delta) for r in rows for delta in SPEC["context_ms"]
                if allowed(key(r,"start"))]
    return inventory(rows+contexts)


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch",action="store_true")
    args = parser.parse_args()
    rows = ledger()
    jobs = [job for job,v in known(rows).items() if v[0]=="missing"]
    print(len(jobs),"missing",flush=True)
    if jobs and args.fetch:
        fetch(jobs)
