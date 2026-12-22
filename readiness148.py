"""Sample the published 105 preview and read durable prospective clocks without changing 105."""
import json
import sqlite3
from contextlib import closing
import numpy as np
import observe105 as w
from observe105 import m,STEP,OPEN,CLOSE,DAY,START,MINUTE

ROOT=m.BASE/"reports/fast148"


def slots(now):
    if now<START+OPEN+MINUTE:
        return 0
    days,rest=divmod(now-START-MINUTE,DAY)
    return days*w.SLOTS+max(0,min(w.SLOTS,(rest-OPEN)//STEP+1))


def describe(rows):
    if not rows:
        return dict(n=0)
    times=np.array([(saved-at)/1000 for at,saved in rows])
    m.check(len(set(at for at,_ in rows))==len(rows) and times.min()>=0,"Invalid samples")
    return dict(n=len(rows),first=rows[0][0],last=rows[-1][0],median=float(np.median(times)),
                max=float(times.max()),over15=int((times>15).sum()),over13=int((times>13).sum()))


def sample():
    version=w.version()
    status=json.loads((w.OUT/"status.json").read_text())
    now=w.millis()
    m.check(status["version"]==version and status["active"] and not status["error"]
            and 0<=now-status["updated"]<120000,"Observer not ready")
    ROOT.mkdir(exist_ok=True,parents=True)
    file=ROOT/"preview.json"
    values=json.loads(file.read_text()) if file.exists() else {}
    row=status["last"]
    if row and row.get("preview"):
        at=row["at"]
        if at<START and at%STEP==0 and OPEN<=at%DAY<=CLOSE and row["saved"]<=now:
            values[str(at)]=row["saved"]
            m.atomic(file,json.dumps(values,indent=2))
    with closing(sqlite3.connect((w.ROOT/"decisions.sqlite3").as_uri()+"?mode=ro",uri=True)) as db:
        records=db.execute("select at,saved from observations where at<=? and version=? order by at",
                           (now-MINUTE,version)).fetchall()
    result=dict(asof=now,version=version,preview=describe(sorted((int(k),v) for k,v in values.items())),
                recorded=describe(records),missing=slots(now)-len(records))
    m.atomic(ROOT/"readiness.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    sample()
