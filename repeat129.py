"""Exploratory confirmation rule. Use only a previous qualifying clock from the same UTC day."""
import csv
import json
import numpy as np
import score129 as s
from score129 import ROOT,WINDOWS,SCENARIOS,STEP,bootstrap,m,a,sim,DAYS


def repeated(rows):
    last=None
    for row in rows:
        at=int(row["minute"])
        m.check(last is None or last<at,"Wrong order")
        if last is not None and at-last<=60:
            yield row
        last=at


def replay(events,files,skip=None):
    accounts={(window,sc):s.q.Account("repeat",sc,excluded=() if skip is None else skip[window,sc],
                                      diagnostics=False) for window in WINDOWS for sc in SCENARIOS}
    for i,day in enumerate(DAYS):
        blank=np.zeros((s.o.N,8))
        score=blank.copy()
        for row in repeated(events.get(day,[])):
            score[int(row["minute"])//STEP,m.ASSETS.index(row["lag"])]=1.
        books={}
        def market(k):
            if k not in books:
                books[k]=sim.tape.read(day,m.ASSETS[k],files)
            return books[k]
        for window in ("all","older" if i<s.c.SPLIT else "recent"):
            for sc in SCENARIOS:
                acc=accounts[window,sc]
                offset=len(acc.orders)
                before=len(acc.ledger)
                acc.day(day,score,blank,blank,market,lambda k,t,state:s.hold(t,state))
                fills={at:tx for _,at,_,_,tx in acc.ledger[before:]}
                for _,at,asset,_,_,_,cap,filled,_ in acc.orders[offset:]:
                    tx=fills.get(at)
                    m.check(filled==(tx is not None),"Order mismatch")
                    s.verify.verify(market(m.ASSETS.index(asset)),at,cap,sc,tx,at+60)
    return accounts


def run():
    report=a.ready94.load(ROOT/"result.json")
    audit=a.ready94.load(ROOT/"audit.json")
    m.check(report["code"]==s.version() and audit["source"]==m.digest(ROOT/"result.json")
            and all(m.digest(ROOT/k)==v for k,v in report["files"].items()),"Reference mismatch")
    with (ROOT/"orders.csv").open(newline="") as src:
        selected={(r["day"],r["minute"]) for r in csv.DictReader(src) if
            (r["window"],r["sample"],r["arm"],r["scenario"])==("all","all","lag","normal")}
    with (ROOT/"events.csv").open(newline="") as src:
        blocked=[r for r in csv.DictReader(src) if (r["day"],r["minute"]) not in selected]
    byday={}
    for row in blocked:
        byday[row["day"]]=byday.get(row["day"],0.)+float(row["net"])
    attribution=dict(count=len(blocked),days=len(byday),net=sum(byday.values()),ex3=sum(sorted(byday.values())[:-3]))
    with (ROOT/"daily.csv").open(newline="") as src:
        baseline={r["day"]:float(r["net"]) for r in csv.DictReader(src) if
            (r["window"],r["sample"],r["arm"],r["scenario"])==("all","all","lag","normal")}
    events,_=s.read()
    files=sim.tape.manifest()
    main=replay(events,files)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
    alt=replay(events,files,skip)
    stats={}
    orders=[]
    for window in WINDOWS:
        stats[window]={}
        for sc in SCENARIOS:
            key=window,sc
            acc=main[key]
            result=dict(all=acc.summary(),ex3=alt[key].summary(),omitted=skip[key])
            if key==("all","normal"):
                result["bounds"]=bootstrap(list(acc.daily.values()),[baseline[day] for day in DAYS])
                result["bounds"]["vs_original"]=result["bounds"].pop("vs_price")
            for tag,group in (("all",acc),("ex3",alt[key])):
                orders.extend((*key,tag,day,at,asset,cap,filled,net)
                    for day,at,asset,_,_,_,cap,filled,net in group.orders)
            stats[window][sc]=result
            print(window,sc,result["all"]["filled"],result["all"]["active_days"],
                  round(result["all"]["net"],2),round(result["ex3"]["net"],2),flush=True)
    path=ROOT/"repeat_orders.csv"
    m.save_csv(path,"window scenario sample day minute asset cap filled net",orders)
    data=dict(code=m.digest(m.BASE/"repeat129.py"),audit=m.digest(ROOT/"audit.json"),sha=m.digest(path),
        blocked=attribution,results=stats)
    m.atomic(ROOT/"repeat.json",json.dumps(data,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
