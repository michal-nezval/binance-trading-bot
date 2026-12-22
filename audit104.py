"""Reconcile each USDC replay by traversing individual prints and rechecking the stop."""
import csv
import json
from collections import defaultdict,deque
import audit99
import replay104 as p
from replay104 import r,m,o,s,a,tape,ROOT


def ledger(info,name):
    path=ROOT/f"{name}.csv"
    m.check(info["files"][name]==m.digest(path),"Changed ledger")
    groups=defaultdict(deque)
    with path.open(newline="") as src:
        for row in csv.DictReader(src):
            groups[tuple(row[k] for k in ("block","arm","scenario","variant"))].append(row)
    return groups


def run():
    info=a.ready94.load(ROOT/"result.json")
    m.check(info["inputs"]==p.version(),"Changed evidence")
    raw=s.load()
    files=tape.manifest()
    inventory=p.inventory()
    markets={}
    for day,record in inventory.items():
        markets[day]=p.original(record,raw["old_usdc"][day]["signal"])
    days,orders,trades=[ledger(info,k) for k in ("days","orders","trades")]
    count=attempted=accounts=0
    for label,block in info["groups"].items():
        grid={**raw["old_usdc"],**raw["prints"]} if label=="combined" else raw[label]
        for arm,sc in r.KEYS:
            actual={}
            for kind,stats in block[sc]["arms"][arm].items():
                key=label,arm,sc,kind
                skip=[] if kind=="standard" else [r.OUTLIER] if kind=="without_oct10" else sorted(
                    actual,key=actual.get,reverse=True)[:3]
                m.check(skip==stats["omitted"] and not stats["halt"],"Unexpected account exclusions")
                cash=r.q.INITIAL
                n=0
                for d,item in grid.items():
                    row=days[key].popleft()
                    m.check(row["day"]==d,"Date mismatch")
                    signal=item["signal"]
                    net=0.
                    if d not in skip and signal and signal[arm] is not None:
                        asset=signal["asset"]
                        minute=signal[arm]
                        if d not in markets:
                            markets[d]=tape.read(d,asset,files)
                        cap=min(o.f.TICKET,cash*o.f.PLAN["limit"])
                        buy=orders[key].popleft()
                        m.check((buy["day"],int(buy["minute"]),buy["asset"])==(d,minute,asset),"Wrong order")
                        attempted+=1
                        audit99.match(buy["budget"],cap)
                        outcome=audit99.reprice(markets[d],sc,minute,cap)
                        m.check((buy["filled"]=="True")==bool(outcome),"Missing fill")
                        if outcome:
                            trade=trades[key].popleft()
                            m.check((trade["day"],int(trade["minute"]),trade["asset"])==(d,minute,asset),
                                    "Unmatched execution")
                            for field,v in outcome.items():
                                audit99.match(trade[field],v)
                            net=outcome["net"]
                            n+=1
                        audit99.match(buy["net"],net)
                    audit99.match(row["net"],net)
                    cash+=net
                    if kind=="standard":
                        actual[d]=float(row["net"])
                m.check(n==stats["filled"],"Wrong fill count")
                audit99.match(cash-r.q.INITIAL,stats["net"])
                count+=n
                accounts+=1
    m.check(all(not any(table.values()) for table in (days,orders,trades)),"Extra records")
    report=dict(accounts=accounts,orders=attempted,trades=count,event_days=len(markets),
                source=m.digest(ROOT/"result.json"),review=m.digest(m.BASE/"audit104.py"),
                executor=m.digest(m.BASE/"audit99.py"))
    m.atomic(ROOT/"audit.json",json.dumps(report,indent=2))
    print(report)


if __name__=="__main__":
    m.lower_priority()
    run()
