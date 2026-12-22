"""Verify the entry chronology and attribute differences between account paths."""
import json
import score161 as s
from score161 import e,m,ROOT,LOAD
from collections import defaultdict


def table(name):
    result=defaultdict(dict)
    import csv
    with (ROOT/name).open(newline="",encoding="utf-8-sig") as file:
        for r in csv.DictReader(file):
            rows=result[r["window"],r["cost"],r["arm"],r["tag"]]
            m.check(r["day"] not in rows,"Duplicate")
            rows[r["day"]]=r
    return result


def selection(group,arm):
    for name in ("broad2","broad3"):
        if (arm=="base" and name=="broad2") or (arm in ("only2","always2") and name=="broad3"):
            continue
        if name in group and (arm=="always2" or group[name]["value"]>0):
            return group[name]


def effect(base,seq):
    out=defaultdict(list)
    for d in sorted(set(base)|set(seq)):
        before,after=base.get(d),seq.get(d)
        key="additional" if not before else "omitted" if not after else (
            "same" if before["minute"]==after["minute"] else "earlier")
        if key=="earlier":
            m.check(int(before["minute"])>int(after["minute"]),"Delayed choice")
        out[key].append((float(before["net"]) if before else 0.,float(after["net"]) if after else 0.))
    return {k:[len(v),sum(x for x,y in v),sum(y for x,y in v)] for k,v in out.items()}


def run():
    data=LOAD(ROOT/"result.json")
    m.check(data["code"]==s.version() and all(m.digest(ROOT/k)==v for k,v in data["files"].items()),"Drift")
    signals=LOAD(ROOT/"signals.json")["days"]
    orders=table("orders.csv")
    daily=table("daily.csv")
    counts=fills=0
    effects={}
    for w,days in e.prior.WINDOWS.items():
        for sc in e.RULES:
            a=orders[w,sc,"base","standard"]
            b=orders[w,sc,"sequence","standard"]
            effects[w+"/"+sc]=effect(a,b)
            for arm in s.ARMS:
                for kind,stats in data["groups"][w][sc][arm].items():
                    key=w,sc,arm,kind
                    path={d:float(r["net"]) for d,r in daily.pop(key).items()}
                    txs=orders.pop(key)
                    m.check(list(path)==list(days) and len(txs)==stats["submitted"],"Missing days")
                    if kind=="standard":
                        skip=sorted(path,key=path.get,reverse=True)[:3]
                    else:
                        m.check(stats["omitted"]==skip,"Top 3")
                    cash=10000.
                    n=0
                    for d,val in path.items():
                        expected=selection(signals.get(d,{}),arm)
                        trade=txs.get(d)
                        active=d not in stats["omitted"] and (not stats["halt"] or d<=stats["halt"].split()[-1])
                        m.check(bool(trade)==bool(active and expected),"Wrong proposal")
                        if trade:
                            m.check((trade["asset"],int(trade["minute"]))==(expected["asset"],expected["immediate"]),"Wrong entry")
                            e.match(float(trade["cap"]),min(2000,cash*.2))
                            n+=int(trade["filled"])
                        e.match(val,float(trade["net"]) if trade else 0.)
                        cash+=val
                    m.check(n==stats["filled"],"Fill mismatch")
                    e.match(cash-10000,stats["net"])
                    counts+=1
                    fills+=n
    m.check(not daily and not orders and fills==data["checked"],"Leftover rows")
    audit=dict(accounts=counts,fills=fills,effects=effects,source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit161.py"))
    m.atomic(ROOT/"audit.json",json.dumps(audit,indent=2))
    print(counts,fills,effects["combined/normal"])
    for arm in s.ARMS:
        stats=data["groups"]["combined"]["normal"][arm]["standard"]
        print(arm,stats["annualized_pct"],stats["drawdown_pct"])


if __name__=="__main__":
    run()
