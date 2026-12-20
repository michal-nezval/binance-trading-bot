"""Locate the final pre-decision book for all in-window single proposals."""
from pathlib import Path
import json
import numpy as np
from priority84 import fetch,allowed,key,check,digest
from depth66 import inventory
from analog82 import parent,BASE,DATES,ASSETS
from history24_source import EARLIEST
from prints81 import stamp,utc

OUT = Path("reports/filter85")
SPEC = json.loads(Path("plan85.json").read_text())


def proposals():
    check(digest(BASE/"result.json")==SPEC["parent"],"Changed result")
    p = parent()["single"]
    p[DATES<stamp(EARLIEST.isoformat())] = 0.
    rows = []
    for d,i,a in np.argwhere(p>0):
        at = int(DATES[d]+i*900000)
        row = dict(d=int(d),i=int(i),a=int(a),at=at,decision=utc(at),asset=ASSETS[a],start=at-1000,end=at-1000)
        rows.append(row)
    return p,rows


def known(rows):
    return inventory([r for r in rows if allowed(key(r,"start"))])


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch",action="store_true")
    args = parser.parse_args()
    p,rows = proposals()
    jobs = [job for job,v in known(rows).items() if v[0]=="missing"]
    print(len(jobs),"missing",flush=True)
    if jobs and args.fetch:
        fetch(jobs)
