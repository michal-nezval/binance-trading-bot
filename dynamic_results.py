"""Reconcile the independent entry experiments and full-account exit experiments."""
import csv
import math
from collections import defaultdict
from dynamic_hour import OUT
from dynamic_books import OFFSETS
from dynamic_archive import slots,resets
from report import save_csv


def read(name):
    with (OUT/(name+".csv")).open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def check():
    matched=set(slots())
    eligible={r[:2] for r in resets()}
    def key(r):
        return r["day"],r["pair"]
    samples=read("books")
    monthly=read("monthly")
    ledger=defaultdict(list)
    for r in read("book-events"):
        ledger[r["day"],r["offset"],r["account"]].append(r)
    for r in samples:
        for account in ("20","22"):
            events=ledger[r["day"],r["offset"],account]
            if bool(events)!=(account=="20" or r["status"]=="pass"):
                raise ValueError("Unexpected entry")
            if events and events[0]["side"]!="BUY":
                raise ValueError("Incomplete history")
            for field,sign in (("quantity",1),("value",-1)):
                v=math.fsum((1 if e["side"]=="BUY" else -1)*float(e[field]) for e in events)
                expected=0. if field=="quantity" else float(r["net"+account])
                if abs(sign*v-expected)>1e-8:
                    raise ValueError("Incomplete ledger")
    summary=[]
    for name,rows,expected in [("book_matched",[r for r in samples if r["matched"]=="1"],matched),
                               *[("monthly_"+m,[r for r in monthly if r["market"]==m],eligible) for m in ("normal","thin")]]:
        for offset in OFFSETS:
            batch=[r for r in rows if int(r["offset"])==offset]
            if {key(r) for r in batch}!=expected or len(batch)!=len(expected):
                raise ValueError("Missing or repeated signal")
            allowed=[r for r in batch if r["status"]=="pass"]
            if any(float(r["net22"]) for r in batch if r["status"]=="weak"):
                raise ValueError("Gain on filtered signal")
            summary.append([name,offset,len(batch),len(allowed),sum(float(r["net20"])>0 for r in batch),
                            sum(float(r["net22"])>0 for r in allowed),
                            math.fsum(float(r["net20"]) for r in batch),math.fsum(float(r["net22"]) for r in batch)])
    save_csv(OUT/"comparison.csv","sample offset signals accepted wins20 wins22 net20 net22",summary)
    for r in summary:
        print(*r[:6],*(round(x,4) for x in r[6:]))
    for ref in read("hour"):
        trades=[r for r in read("trades") if all(r[k]==ref[k] for k in ("market","period","variant"))]
        if any(float(r["unsold"]) for r in trades) or abs(math.fsum(float(r["pnl"]) for r in trades)-float(ref["net_usdt"]))>1e-8:
            raise ValueError("Incorrect portfolio reconciliation")


if __name__=="__main__":
    check()
