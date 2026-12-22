"""Reconcile chronology and quantify how often early commitments consumed a better opportunity."""
from collections import defaultdict
import csv
import json
import score143 as z
from score143 import ROOT,e,m,LOAD,WINDOWS


def read(key):
    with (ROOT/key).open(newline="") as src:
        for r in csv.DictReader(src):
            yield (r["window"],r["scenario"],r["arm"],r["tag"]),r


def run():
    data=LOAD(ROOT/"result.json")
    m.check(data["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in data["files"].items()),
            "Changed trial")
    events,_=z.s.read()
    orders={}
    for key,r in read("orders.csv"):
        k=key,r["day"]
        m.check(k not in orders,"Multiple daily proposals")
        orders[k]=r
    daily=defaultdict(dict)
    for key,r in read("daily.csv"):
        m.check(r["day"] not in daily[key],"Duplicate day")
        daily[key][r["day"]]=float(r["net"])
    fills=0
    for key,rows in daily.items():
        w,sc,arm,tag=key
        kind,name=z.ARMS[arm]
        stats=data["groups"][w][sc]["arms"][arm][tag]
        cash=e.q.INITIAL
        m.check(tuple(rows)==tuple(WINDOWS[w]),"Missing days")
        count=0
        for day,net in rows.items():
            g=events.get(day,{})
            eligible=[(t,origin,k) for origin,(t,k) in g.items() if kind in (origin,"either")]
            active=eligible and day not in stats["omitted"] and (not stats["halt"] or day<=stats["halt"][-10:])
            order=orders.pop((key,day),None)
            if not active:
                m.check(not order and net==0.,"Unexpected purchase")
                continue
            t,origin,asset=min(eligible)
            m.check((int(order["minute"]),order["origin"],order["asset"])==(t,origin,asset),"Wrong clock")
            e.match(float(order["cap"]),min(500,cash*.05))
            e.match(net,float(order["net"]))
            count+=int(order["filled"])
            cash+=net
        e.match(cash-e.q.INITIAL,stats["net"])
        m.check(count==stats["filled"],"Trade count")
        fills+=count
    m.check(not orders and len(daily)==216 and fills==data["checked"],"Incomplete simulation")
    fast,combined=[daily["combined","normal",arm,"standard"] for arm in ("fast_learned","either_learned")]
    collisions=[]
    for d,g in events.items():
        if "slow" in g and "fast" in g and g["slow"][0]<g["fast"][0]:
            collisions.append((d,*g["slow"],*g["fast"],g["fast"][0]-g["slow"][0],combined[d],fast[d],combined[d]-fast[d]))
    effects=data["groups"]["combined"]["normal"]["effects"]
    e.match(sum(r[-1] for r in collisions),effects["replaced"]["gain"])
    m.check(len(collisions)==effects["replaced"]["days"],"Bad collision count")
    path=ROOT/"collisions.csv"
    m.save_csv(path,"day early_minute early_coin fast_minute fast_coin gap early_net fast_net difference",collisions)
    doc=dict(code=m.digest(m.BASE/"audit143.py"),source=m.digest(ROOT/"result.json"),verified=len(daily),
        fills=fills,collisions=len(collisions),sha=m.digest(path),within_hour=sum(r[5]<=60 for r in collisions),
        earlier_worse=sum(r[-1]<0 for r in collisions),worst=min(collisions,key=lambda r:r[-1]),
        outside_hour=sum(r[-1] for r in collisions if r[5]>60))
    m.atomic(ROOT/"audit.json",json.dumps(doc,indent=2,allow_nan=False))
    print(doc)


if __name__=="__main__":
    run()
