"""Audit sizing, timing and cash, then compare identical historical periods after costs."""
from collections import defaultdict
from datetime import date
import math
from pathlib import Path
import numpy as np

from lag25 import OUT as QA
from learner24 import dump
from market import stamp
from regime25_replay import DEST as PRIOR
from report import save_csv,atomic
from review25 import load
from sizing25 import ARMS,volatility,fraction
from sizing25_replay import DEST,DATES,lower_priority
from sizing25_minutes import MODES
from ws_paper import CAPITAL,MIN,LIMIT,BUY,SELL,FEE


def check(ok,why):
    if not ok:
        raise ValueError(why)


def close(x,y):
    return math.isclose(x,y,abs_tol=1e-8,rel_tol=1e-11)


def inputs():
    rows=[]
    orders=[]
    for day in DATES:
        daily=load(DEST/f"{day}-daily.csv")
        filled=load(DEST/f"{day}-orders.csv")
        samples=defaultdict(list)
        for q in load(DEST/f"{day}-samples.csv"):
            check(q["day"]==day,"Wrong bid date")
            samples[q["arm"],q["asset"],q["signal"]].append((int(q["time"]),float(q["bid"])))
        for r in daily+filled:
            check(r["day"]==day,"Wrong session")
            r["mode"]="book"
        prior=[r for r in load(PRIOR/f"{day}-orders.csv") if r["rule"]=="flow60"]
        full=[r for r in filled if r["arm"]=="full"]
        check(len(prior)==len(full) and all(all(v==p[k] for k,v in r.items()
              if k not in ("vol","fraction","arm","mode")) for r,p in zip(full,prior)),
              "Original flow fills changed")
        for r in filled:
            t=int(r["signal"])
            window=samples.pop((r["arm"],r["asset"],r["signal"]))
            check(len(window)==15 and window[-1][0]==t and all(
                0<=t-(14-i)*MIN-at<=15000 for i,(at,_) in enumerate(window)),"Future or stale quote")
            check(close(float(r["vol"]),volatility([p for _,p in window])),"Wrong volatility")
        check(not samples,"Unmatched quotes")
        rows.extend(daily)
        orders.extend(filled)
    return rows+load(DEST/"minutes-days.csv"),orders+load(DEST/"minutes-orders.csv")


def audit(rows,orders):
    grouped=defaultdict(list)
    result=[]
    rules={m.name:m for m in MODES}
    days=[r["date"] for r in load(QA/"days.csv") if r["used"]=="1"]
    for r in orders:
        grouped[r["mode"],r["arm"],r["day"]].append(r)
    grid={(d["mode"],d["arm"],d["day"]):d for d in rows}
    check(len(grid)==len(rows),"Duplicate day")
    for mode in ("book",*rules):
        book=mode=="book"
        for arm in ARMS:
            balance=CAPITAL
            ready=0
            for day in (DATES if book else days):
                key=mode,arm,day
                d=grid.pop(key)
                trades=grouped.pop(key,[])
                check(len(trades)==int(d["trades"])<=3,"Trade count")
                if book:
                    balance=CAPITAL
                else:
                    check(close(balance,float(d["start"])),"Wrong starting balance")
                start=balance
                for r in trades:
                    signal,entry,decision,end=[int(r[k]) for k in ("signal","entry","decision","exit")]
                    if book:
                        check(1000<=entry-signal<=5000 and end-decision>=1000,"Invalid book delay")
                        buy,sell=BUY,SELL
                    else:
                        rule=rules[mode]
                        check(entry-signal==rule.delay and end-decision>=rule.delay,"Invalid candle delay")
                        signal,entry,decision,end=[stamp(day)+i*MIN for i in (signal,entry,decision,end)]
                        buy,sell=(1+FEE)*(1+rule.slip),(1-FEE)*(1-rule.slip)
                    check(ready<=signal<entry<decision<end and stamp(day)<=signal and
                          end<stamp(day)+1440*MIN,"Trade chronology")
                    ready=end+30*MIN
                    vol,limit,cost,out,gross,pnl=[float(r[k]) for k in ("vol","fraction","cost","proceeds","gross","net")]
                    check(close(limit,fraction(arm,vol)) and 0<limit<=LIMIT,"Bad limit")
                    check(10*buy-1e-8<=cost<=balance*limit+1e-8,"Invalid position size")
                    check(close(out-cost,pnl) and close(out/sell-cost/buy,gross),"Unreconciled costs")
                    balance+=pnl
                check(close(balance-start,float(d["net"])),"Unreconciled day")
                if not book:
                    check(close(balance,float(d["end"])),"Wrong closing balance")
                result.append(dict(mode=mode,arm=arm,day=day,trades=len(trades),
                    wins=sum(float(r["net"])>0 for r in trades),reduced=sum(float(r["fraction"])<LIMIT for r in trades),
                    large=sum(float(r.get("participation",0))>.01 for r in trades),
                    interrupted=sum(int(r.get("gap",0)) for r in trades),
                    cost=math.fsum(float(r["cost"]) for r in trades),
                    risk=math.fsum(float(r["cost"])*float(r["vol"]) for r in trades),
                    gross=math.fsum(float(r["gross"]) for r in trades),
                    net=math.fsum(float(r["net"]) for r in trades)))
    check(not grid and not grouped,"Unmatched sessions")
    return result


def aggregate(rows):
    n=len(rows)
    pnl=[r["net"] for r in rows]
    total={k:math.fsum(r[k] for r in rows) for k in ("cost","risk","net","gross")}
    count={k:sum(r[k] for r in rows) for k in ("trades","wins","reduced","large","interrupted")}
    tail=sorted(pnl)[:math.ceil(n/10)]
    return dict(days=n,**count,**total,worst=min(pnl),tail=math.fsum(tail)/len(tail),
                without_best=total["net"]-max(pnl),
                per1000=1000*total["net"]/total["cost"] if total["cost"] else None)


def effect(dynamic,control,by_week,scale="cost"):
    """Equalize aggregate cost or volatility exposure ex post. Resample paired days or weeks."""
    blocks=defaultdict(lambda:np.zeros(4))
    for a,b in zip(dynamic,control,strict=True):
        check(a["day"]==b["day"],"Unpaired session")
        day=date.fromisoformat(a["day"])
        key=day.isocalendar()[:2] if by_week else day
        blocks[key]+=[a["net"],a[scale],b["net"],b[scale]]
    data=np.array(list(blocks.values()))
    rng=np.random.default_rng(2517)
    weights=rng.multinomial(len(data),np.full(len(data),1/len(data)),size=2000)
    net,cost,ref,exposure=(weights@data).T
    valid=(cost>0)&(exposure>0)
    pooled=data.sum(axis=0)
    if pooled[1]<=0 or pooled[3]<=0 or not valid.any():
        return dict(extra=None,low=None,high=None,blocks=len(data))
    draws=net[valid]-ref[valid]*cost[valid]/exposure[valid]
    lo,hi=np.quantile(draws,[.025,.975])
    return dict(extra=float(pooled[0]-pooled[2]*pooled[1]/pooled[3]),
                low=float(lo),high=float(hi),blocks=len(data))


def summarize(daily):
    totals=[]
    effects=[]
    for mode in ("book",*(r.name for r in MODES)):
        for period in ("all","first","last"):
            split="2026" if mode=="book" else "2025"
            selection=[r for r in daily if r["mode"]==mode and
                       (period=="all" or (r["day"][:4]<split)==(period=="first"))]
            groups={arm:[r for r in selection if r["arm"]==arm] for arm in ARMS}
            for arm,values in groups.items():
                totals.append(dict(mode=mode,period=period,arm=arm,**aggregate(values)))
                if arm!="adaptive":
                    for scale in ("cost","risk"):
                        effects.append(dict(mode=mode,period=period,arm=arm,scale=scale,
                                            **effect(groups["adaptive"],values,mode!="book",scale)))
    return totals,effects


def main():
    rows,orders=inputs()
    daily=audit(rows,orders)
    totals,effects=summarize(daily)
    for name,records in [("summary",totals),("effects",effects),("daily",daily),
                         ("book-orders",[r for r in orders if r["mode"]=="book"])]:
        save_csv(DEST/(name+".csv")," ".join(records[0]),[list(r.values()) for r in records])
    for r in totals+effects:
        if r["period"]=="all" and r["mode"] in ("normal","book"):
            print(r)
    template=Path(__file__).with_name("sizing25_review.html").read_text(encoding="utf-8")
    reference={(r["day"],r["asset"],r["signal"]):r for r in orders if r["mode"]=="book" and r["arm"]=="full"}
    cuts=[]
    for r in orders:
        if r["mode"]!="book" or r["arm"]!="adaptive" or float(r["fraction"])>=LIMIT:
            continue
        orig=reference.get((r["day"],r["asset"],r["signal"]))
        cuts.append(dict(day=r["day"],asset=r["asset"],signal=int(r["signal"]),vol=float(r["vol"]),
                         cost=float(r["cost"]),net=float(r["net"]),base=float(orig["cost"]) if orig else None,
                         prior=float(orig["net"]) if orig else None))
    atomic(DEST/"index.html",template.replace("__DATA__",dump(dict(totals=totals,effects=effects,
           cuts=cuts,book=[r for r in daily if r["mode"]=="book"]))))


if __name__=="__main__":
    lower_priority()
    main()
