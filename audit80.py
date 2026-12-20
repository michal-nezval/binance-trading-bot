"""Reconcile the reserve filter using unmodified source ZIPs and the minute-stop verifier."""
from collections import defaultdict
from pathlib import Path
import json
import numpy as np
from margin80 import OUT,SPEC,frozen
from bench80 import (ARMS,QUOTES,ASSETS,TICKET,PLAN,DATES,DAY,read,verify,stamp,minute,
                     check,compare,lower_priority,digest,atomic,save_csv)
from audit79 import verify as reconcile,circle,tether


def audit(folder,scores,arms):
    lower_priority()
    result = json.loads((folder/"result.json").read_text())
    for f,h in result["sources"].items():
        check(digest(Path(f))==h,"Stale code")
    for f,h in result["files"].items():
        check(digest(folder/f)==h,"Changed results")
    grouped,totals = defaultdict(list),defaultdict(list)
    cash,locked = defaultdict(lambda:PLAN["initial_cash"]),defaultdict(str)
    def key(r):
        return r["arm"],r["quote"],r["scenario"]
    for r in read("trades.csv",folder):
        k = key(r)
        t = r["decision"]
        check(locked[k]<t<r["entry"]<=r["last_attempt"] and t[:10]==r["last_attempt"][:10],"Overlap")
        locked[k] = r["last_attempt"]
        compare(min(TICKET,cash[k]*PLAN["limit"]),r["budget"])
        d = (stamp(t[:10])-int(DATES[0]))//DAY
        x = scores[k[:2]][d,minute(t)//15]
        check(x.max()>0 and ASSETS[x.argmax()]==r["asset"],"Wrong selection")
        compare(r["forecast_bp"],x.max())
        cash[k] += float(r["net"])
        grouped[k[1],t[:7],r["asset"]].append(r)
    for (q,m,a),batch in grouped.items():
        raw = (circle if q=="USDC" else tether)(a,m)
        for r in batch:
            totals[key(r)].append(reconcile(r,raw))
    rows = read("simulation.csv",folder)
    expected = {(arm,q,s) for arm in arms for q in QUOTES for s in PLAN["scenarios"]}
    check(len(rows)==len(expected) and {key(r) for r in rows}==expected,"Incomplete simulations")
    costs = []
    for r in rows:
        k = key(r)
        compare(len(totals[k]),r["trades"])
        compare(cash[k]-PLAN["initial_cash"],r["net"])
        values = np.asarray(totals[k]).reshape(-1,4).sum(0)
        compare(values[-1],r["net"])
        costs.append([*k,len(totals[k]),*values])
    save_csv(folder/"costs.csv","arm quote scenario trades gross fees slippage net",costs)
    info = dict(confirmed=sum(map(len,totals.values())),archives=len(grouped),accounts=len(rows),
                result=digest(folder/"result.json"),code=digest(Path(__file__)))
    atomic(folder/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    scores = frozen()
    approved = {}
    for k,p in scores.items():
        direct = scores["single",k[1]]
        out = np.zeros_like(p)
        for d,i in np.argwhere(p.max(2)>0):
            a = p[d,i].argmax()
            if direct[d,i,a]>SPEC["reserve_bp"]:
                out[d,i,a] = p[d,i,a]
        approved[k] = out
    audit(OUT,approved,ARMS)
