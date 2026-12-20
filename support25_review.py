"""Cross-check raw taker sales against every saved level before publishing."""
from bisect import bisect_left,bisect_right
from collections import defaultdict
import csv
import io
import math
from pathlib import Path
from zipfile import ZipFile

from archive25 import checked,MARKETS
from learner24 import dump
from market import stamp
from regime25_archive import lower_priority
from regime25_replay import DEST as PRIOR
from report import atomic,save_csv
from review25 import load
from support25 import ARMS,FIELDS,allowed,classify
from support25_replay import DEST,DATES
from ws_paper import BUY,SELL,CAPITAL,MIN,LIMIT

STATES=("faded","held","consumed","untested","unknown","missing")


def check(ok,why):
    if not ok:
        raise ValueError(why)


def eq(a,b):
    return math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-7)


def trade_index(asset,day):
    path=checked(asset,day)
    by_price=defaultdict(list)
    times=[]
    with ZipFile(path) as archive,archive.open(path.stem+".csv") as stream:
        for r in csv.reader(io.TextIOWrapper(stream,encoding="ascii")):
            if r[6]=="True":
                p=float(r[1])
                t=int(r[5])
                times.append(t)
                by_price[p].append((t,p*float(r[2])))
    check(all(a<=b for a,b in zip(times,times[1:])),"Reversed sales")
    return times,by_price


def audit_levels(r,rows,index):
    if r["state"]=="missing":
        check(not rows and not any(r[k] for k in FIELDS[:-1]),"Missing quote with invented data")
        return
    signal,start,end,last=(int(r[k]) for k in ("signal","start","end","last"))
    check(34000<=signal-start<=36000 and 4000<=signal-end<=6000,"Look-ahead in quotes")
    times,by_price=index
    lo,hi=(start-1000)*1000,(end+1000)*1000
    j=bisect_right(times,hi)
    expected=times[j-1] if j and times[j-1]>=lo else 0
    check(last==expected and last<=(signal-3000)*1000,"Wrong last trade time")
    prices=[float(x["price"]) for x in rows]
    check(len(prices)==5 and all(a>b for a,b in zip(prices,prices[1:])) and prices[-1]>0,
          "Missing or unordered levels")
    for x,p in zip(rows,prices):
        seq=by_price.get(p,[])
        window=seq[bisect_left(seq,(lo,)):bisect_right(seq,(hi,math.inf))]
        padded=math.fsum(v for t,v in window)
        sold=math.fsum(v for t,v in window if start<t//1000<=end)
        check(eq(x["sold"],sold) and eq(x["padded"],padded),"Wrong price or direction of taker sale")
        initial=float(x["initial"])
        unseen=initial if x["final"]=="" else 0.
        kept=min(initial,float(x["final"] or 0))
        drop=initial-kept-unseen
        explained=min(drop,padded)
        check(initial>0 and kept>=0 and eq(x["kept"],kept) and eq(x["unseen"],unseen)
              and eq(x["covered"],explained) and eq(x["lost"],drop-explained),"Bad decomposition")
    totals=[math.fsum(float(x[k]) for x in rows) for k in FIELDS[3:-1]]
    for k,value in zip(FIELDS[3:-1],totals):
        check(eq(r[k],value),"Level sum mismatch")
    initial,kept,sold,covered,lost,unseen=totals
    check(eq(initial,kept+covered+lost+unseen) and
          r["state"]==classify(initial,kept,sold,lost,unseen),"Wrong state")


def audit(day):
    daily,orders,checks,levels=[load(DEST/f"{day}-{file}.csv") for file in ("daily","orders","checks","levels")]
    check(all(x["day"]==day for x in daily+orders+checks),"Invalid day")
    check([x["arm"] for x in daily]==list(ARMS) and all(r["arm"] in ARMS for r in orders+checks),"Bad arms")
    old=[r for r in load(PRIOR/f"{day}-orders.csv") if r["rule"]=="flow60"]
    base=[r for r in orders if r["arm"]=="base"]
    check(len(base)==len(old) and all(all(r[k]==v for k,v in x.items() if k not in ("arm","state"))
          for r,x in zip(old,base)),"Original fills changed")
    by_key=defaultdict(list)
    for x in levels:
        by_key[x["asset"],x["signal"]].append(x)
    snapshots={}
    for x in checks:
        k=x["asset"],x["signal"]
        check(k[0] in MARKETS and x["state"] in STATES,"Bad support signal")
        check(x["accept"]==str(int(allowed(x["arm"],x["state"]))),"Wrong entry decision")
        if k in snapshots:
            check(all(x[f]==snapshots[k][f] for f in FIELDS),"Inconsistent shared measurement")
        snapshots[k]=x
    for a in MARKETS:
        sample=[(k,v) for k,v in snapshots.items() if k[0]==a]
        if sample:
            index=trade_index(a,day)
            for k,x in sample:
                audit_levels(x,by_key.pop(k,[]),index)
    check(not by_key,"Orphan levels")
    for d in daily:
        k=d["arm"]
        attempts=[r for r in checks if r["arm"]==k]
        trades=[r for r in orders if r["arm"]==k]
        check(len(attempts)==int(d["checks"]) and len(trades)==int(d["trades"])<=3 and
              sum(r["accept"]=="0" for r in attempts)==int(d["rejected"]),"Count mismatch")
        blocked=defaultdict(int)
        accepted=set()
        for r in attempts:
            sig=int(r["signal"])
            a=r["asset"]
            check(sig>=blocked[a],"Premature retry")
            if r["accept"]=="0":
                blocked[a]=sig+MIN
            else:
                accepted.add((a,r["signal"]))
        cash=CAPITAL
        ready=stamp(day)
        for r in trades:
            key=r["asset"],r["signal"]
            check(key in accepted and snapshots[key]["state"]==r["state"],"Order not authorized")
            sig,e,x,z=(int(r[f]) for f in ("signal","entry","decision","exit"))
            check(ready<=sig and 1000<=e-sig<=5000 and x>e and z>=x+1000 and z<stamp(day)+1440*MIN,
                  "Timing error")
            ready=z+30*MIN
            cost,out=map(float,(r["cost"],r["proceeds"]))
            check(10*BUY-1e-8<=cost<=cash*LIMIT+1e-8 and eq(r["gross"],out/SELL-cost/BUY)
                  and eq(r["net"],out-cost),"Bad fill")
            cash+=out-cost
        check(eq(cash-CAPITAL,d["net"]) and sum(float(x["net"])>0 for x in trades)==int(d["wins"]),
              "Ledger mismatch")
    return daily,orders,checks


def stats(days,orders,period):
    ref={r["day"]:float(r["net"]) for r in days if r["arm"]=="base"}
    for k in ARMS:
        sample=[r for r in days if r["arm"]==k]
        trades=[r for r in orders if r["arm"]==k and r["day"] in ref]
        net=[float(r["net"]) for r in sample]
        diff=[float(r["net"])-ref[r["day"]] for r in sample]
        yield dict(period=period,arm=k,days=len(sample),trades=len(trades),wins=sum(float(r["net"])>0 for r in trades),
                   rejected=sum(int(r["rejected"]) for r in sample),net=math.fsum(net),
                   worst=min(net),without_best=math.fsum(net)-max(net),delta=math.fsum(diff),
                   delta_without_best=math.fsum(diff)-max(diff),changed=sum(abs(x)>1e-7 for x in diff),
                   gaps=sum(int(r["gap"]) for r in trades))


def frozen_stats(days,orders,period):
    """Attribute original fills to the pre-entry filter. No replacements or resizing."""
    calendar={r["day"] for r in days if r["arm"]=="base"}
    original=[r for r in orders if r["arm"]=="base" and r["day"] in calendar]
    for arm in ARMS:
        selected=[r for r in original if allowed(arm,r["state"])]
        daily={d:0. for d in calendar}
        for r in selected:
            daily[r["day"]]+=float(r["net"])
        net=math.fsum(daily.values())
        yield dict(period=period,arm=arm,days=len(calendar),active_days=len({r["day"] for r in selected}),
                   trades=len(selected),wins=sum(float(r["net"])>0 for r in selected),
                   net=net,worst=min(daily.values()),without_best=net-max(daily.values()),
                   skipped_net=math.fsum(float(r["net"]) for r in original if not allowed(arm,r["state"])))


def main():
    days,orders,checks=[],[],[]
    for day in DATES:
        daily,trades,attempts=audit(day)
        days.extend(daily)
        orders.extend(trades)
        checks.extend(attempts)
    totals=[r for period in ("","2025","2026") for r in
            stats([d for d in days if d["day"].startswith(period)],orders,period or "all")]
    frozen=[r for period in ("","2025","2026") for r in
            frozen_stats([d for d in days if d["day"].startswith(period)],orders,period or "all")]
    for name,rows in [("daily",days),("orders",orders),("checks",checks),("totals",totals),("frozen",frozen)]:
        save_csv(DEST/(name+".csv")," ".join(rows[0]),[list(r.values()) for r in rows])
    for r in totals:
        print(r)
    probe=load(DEST/"probe.csv") if (DEST/"probe.csv").exists() else []
    template=Path(__file__).with_name("support25_review.html").read_text(encoding="utf-8")
    base={(r["asset"],r["signal"]) for r in orders if r["arm"]=="base"}
    levels=[r for day in DATES for r in load(DEST/f"{day}-levels.csv") if (r["asset"],r["signal"]) in base]
    data=dict(totals=totals,days=days,orders=orders,checks=checks,probe=probe,levels=levels)
    atomic(DEST/"index.html",template.replace("__DATA__",dump(data).replace("<",r"\u003c")))


if __name__=="__main__":
    lower_priority()
    main()
