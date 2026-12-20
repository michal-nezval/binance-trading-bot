"""Reconcile the paired quote experiment, including missing fills and controls."""
import csv
import json
import math
from pathlib import Path
from hashlib import sha256

from engine import CAPITAL, Costs
from transfer28 import PLAN, OUT, QUOTES, CAP, source, save_csv, atomic, ASSETS


def rows(q, file):
    with (OUT/f"{q}-{file}.csv").open() as f:
        return [r for r in csv.DictReader(f) if r["rule"]==PLAN["rule"]
                and r.get("sizing","matched")=="matched"]


def key(r,q):
    if r["pair"] not in {a+q for a in ASSETS} or r.get("quote",q)!=q:
        raise ValueError("Unexpected pair")
    return r["planned_utc"],r["pair"][:-4]


def reconcile(s,ledger):
    paid = [r for r in ledger if float(r["cost"])>0]
    days = {r.get("planned_utc",r.get("entry"))[:10] for r in paid}
    net,dd,recent,reduced = [float(s[k]) for k in ("net","dd","return_2026","net_replay_ex3")]
    residual = sum(float(r["residual"])>0 for r in ledger)
    if (len(paid)!=int(s["trades"]) or len(days)!=int(s["active_days"])
            or not math.isclose(math.fsum(float(r["net"]) for r in ledger),net,abs_tol=1e-7)
            or not all(map(math.isfinite,(net,dd,recent,reduced))) or dd<0
            or residual!=int(s["unfinished"]) or len(set(s["removed"].split()))!=3):
        raise ValueError("Inconsistent ledger")
    return (len(days)>=PLAN["min_invested_days"] and dd<PLAN["drawdown_limit"]
            and min(net,recent,reduced)>0 and residual==0 and s["passed"]=="1")


def audit(q):
    signals = rows(q,"orders")
    keys = {key(r,q) for r in signals}
    if len(keys)!=len(signals) or not keys or CAPITAL!=PLAN["capital"]:
        raise ValueError("Invalid signal list or capital")
    checks,normal = {},{}
    for kind in ("minute","second"):
        second = kind=="second"
        meta = json.loads((OUT/(q+("-second" if second else "")+"-inputs.json")).read_text())
        if meta["plan"]!=PLAN or any(sha256(Path(p).read_bytes()).hexdigest()!=h
                                      for p,h in meta["sources"].items()):
            raise ValueError("Plan or code changed")
        if second and set(meta["data"])!={r["ms"]+"-"+r["pair"] for r in signals}:
            raise ValueError("Missing second windows")
        summary = rows(q,kind)
        if sorted(s["market"] for s in summary)!=sorted(PLAN[kind+"_scenarios"]):
            raise ValueError("Missing or repeated scenario")
        log = rows(q,"second-trades" if second else "trades")
        for s in summary:
            trades = [r for r in log if r["market"]==s["market"]]
            if len(trades)!=len(keys) or s["quote"]!=q:
                raise ValueError("Incomplete order accounting")
            if second:
                by_key = {key(r,q):r for r in trades}
                if by_key.keys()!=keys:
                    raise ValueError("Unmatched order")
                if s["market"]=="normal":
                    normal = by_key
            elif sorted((r["entry"][:10],r["pair"]) for r in trades)!=sorted(
                    (r["planned_utc"][:10],r["pair"]) for r in signals):
                raise ValueError("Unmatched entry date or pair")
            checks[kind+"-"+s["market"]] = reconcile(s,trades)
    return checks,normal


def passive(q):
    first = source(q,"BTC",PLAN["start"][:7])[1]
    last = source(q,"BTC","2026-11")[-1]
    c = Costs()
    qty = CAPITAL*CAP/(first[0]*c.buy)
    if qty>.02*min(first[4],last[4]):
        raise ValueError("Insufficient traded BTC volume")
    return dict(entry=first[0],exit=last[3],net=qty*last[3]*c.sell-CAPITAL*CAP)


def main():
    summary,orders = {},{}
    for q in QUOTES:
        checks,orders[q] = audit(q)
        summary[q] = dict(passed=all(checks.values()),checks=checks,btc=passive(q))
    common = set.intersection(*(set(d) for d in orders.values()))
    funded = {k for k in common if all(float(d[k]["cost"])>0 for d in orders.values())}
    groups = []
    for q,d in orders.items():
        for label,keys in (("both_filled",funded),("shared_unfilled",common-funded),
                           ("unique",d.keys()-common)):
            trades = [d[k] for k in sorted(keys)]
            groups.append([q,label,len(trades),sum(float(r["cost"])>0 for r in trades),
                           *[math.fsum(float(r[f]) for r in trades) for f in ("budget","cost","net")]])
    save_csv(OUT/"paired.csv","quote group signals funded budget cost net",groups)
    atomic(OUT/"audit.json",json.dumps(summary,indent=2))
    print(summary)


if __name__=="__main__":
    main()
