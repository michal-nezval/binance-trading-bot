"""Reconcile paired days, validate standalone and collision effects and identify the worst fill."""
from collections import defaultdict
import csv
import json
import score140 as z
from score140 import e,m,a,i,ROOT


def run():
    path=ROOT/"result.json"
    result=a.ready94.load(path)
    m.check(result["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in result["files"].items()),
            "Changed trial")
    with (ROOT/"signals.csv").open(newline="") as src:
        signals={(r["day"],r["family"]):(int(r["minute"]),r["asset"]) for r in csv.DictReader(src)}
    ledgers=defaultdict(dict)
    with (ROOT/"orders.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            if (r["window"],r["scenario"],r["tag"])!=("combined","normal","standard"):
                continue
            d=r["day"]
            arm=r["arm"]
            m.check(d not in ledgers[arm],"Repeated order")
            ledgers[arm][d]=r
    attribution={}
    for arm,orders in ledgers.items():
        stats=result["groups"]["combined"]["normal"][arm]["standard"]
        e.match(sum(float(r["net"]) for r in orders.values()),stats["net"])
        m.check(sum(int(r["filled"]) for r in orders.values())==stats["filled"],"Fill mismatch")
    for suffix in ("","_ml"):
        solo,broad,both=(ledgers[k+suffix] for k in ("isolated","shock","either"))
        m.check(set(both)==set(solo)|set(broad),"Missing joint day")
        rows=defaultdict(list)
        for day in sorted(both):
            keys=[signals[day,k] for k in ("shock","isolated") if (day,k) in signals]
            actual=both[day]
            m.check((int(actual["minute"]),actual["asset"])==min(keys,key=lambda r:r[0]),"Future selection")
            tag="shared" if day in solo and day in broad else "extra" if day in solo else "broad"
            rows[tag].append(dict(day=day,**{key:float(v[day]["net"]) if day in v else 0.
                                  for key,v in zip(("single","broad","joint"),(solo,broad,both))}))
        attribution["learned" if suffix else "hour"]={k:dict(days=len(group),
            increment=sum(r["joint"]-r["broad"] for r in group),
            **{name:sum(r[name] for r in group) for name in ("single","broad","joint")},
            collisions=group if k=="shared" else []) for k,group in rows.items()}
    row=min(ledgers["either"].values(),key=lambda r:float(r["net"]))
    d,t,asset,cap=row["day"],int(row["minute"]),row["asset"],float(row["budget"])
    book=e.r.tape.read(d,asset,e.r.tape.manifest())
    tx=e.checked(book,cap,e.RULES["normal"],"hour",(d,t,asset),{},None)
    e.match(tx.net,float(row["net"]))
    m.check(tx.left==0,"Incomplete liquidation")
    event=dict(day=d,minute=t,asset=asset,paid=tx.paid,buy=tx.price,trigger=tx.trigger,
               trigger_price=float(book.close[tx.trigger-1]),sale=tx.sale,last=tx.last,reason=tx.reason,
               sell=tx.price+tx.gross/tx.qty,net=tx.net,return_pct=100*tx.net/tx.paid)
    out=dict(source=m.digest(path),code=m.digest(m.BASE/"audit140.py"),attribution=attribution,worst=event)
    m.atomic(ROOT/"audit.json",json.dumps(out,indent=2,allow_nan=False))
    print(event)
    print(attribution["hour"])


if __name__=="__main__":
    run()
