"""Recheck local sources, windows and exported account paths without network access."""
import csv
import json
import numpy as np
import score156 as s
from score156 import m,t,ROOT,LOAD


def check_window(data,close,raw,at,end):
    m.check(np.array_equal(close,raw[:,3]),"Changed close")
    minute=(data[:,3]//t.MIN).astype(int)
    sell=data[:,4]==1
    m.check(np.isin(minute[~sell],[at+1,at+3]).all() and
            ((minute[sell]>=at+2)&(minute[sell]<end)).all(),"Unexpected minute")
    for side,idx,expected in ((~sell,[at+1,at+3],raw[:,7]),
                              (sell,np.arange(at+2,end),raw[:,5]-raw[:,7])):
        observed=np.bincount(minute[side],weights=data[side,2],minlength=1440)
        m.check(np.allclose(observed[idx],expected[idx],atol=1e-7,rtol=1e-9),"Incomplete volume")
    if end<1440:
        supply=data[sell&(minute>=at+63),1].sum()*.005
        m.check(supply>=500/min(raw[at+1,2],raw[at+3,2]),"Insufficient sale window")


def check_paths(days,stats,orders,daily):
    m.check(list(daily)==list(days) and len(orders)==stats["submitted"],"Missing days")
    m.check(len({r["day"] for r in orders})==len(orders),"Duplicate order")
    trades={r["day"]:r for r in orders}
    m.check(set(trades)<=set(days),"Unknown day")
    filled=0
    cash=10000.
    for d,event in days.items():
        order=trades.get(d)
        signal=event["signal"]
        expected=bool(signal) and d not in stats["omitted"] and (not stats["halt"] or d<=stats["halt"].split()[-1])
        m.check(expected==bool(order),"Ineligible order")
        if order:
            m.check(order["asset"]==signal["asset"] and int(order["minute"])==signal["immediate"],"Wrong entry")
            filled+=int(order["filled"])
            m.check(abs(float(order["budget"])-int(order["cap"])*min(cash/10000,1))<1e-7,"Wrong cap")
        m.check(abs((float(order["net"]) if order else 0)-daily[d])<1e-7,"Daily imbalance")
        cash+=daily[d]
    m.check(abs(cash-10000-stats["net"])<1e-7 and filled==stats["filled"] and
            sum(x>0 for x in daily.values())==stats["winners"],"Wrong account totals")
    return filled


def run():
    report=LOAD(ROOT/"result.json")
    m.check(report["code"]==s.version() and all(m.digest(ROOT/k)==v for k,v in report["files"].items()),"Drift")
    records,calendars=s.read()
    sources,days,events=t.g.signals(False)
    m.check(t.read()==dict(code=t.g.version(),sources=sources,calendar=days,events=list(map(list,events))),
            "Changed event selection")
    verified=0
    for (q,d,at,k),record in zip(events,LOAD(ROOT/"archives.json")["records"],strict=True):
        m.check(t.g.archive(k+q,d,"trades")[0]==record,"Changed archive")
        row=records[q,d,k]
        if "gap" in row:
            continue
        raw=t.monthly(k+q,d[:7])[1][int(d[-2:])-1]
        m.check(m.digest(t.CUT/row["name"])==row["sha"] and raw[:,6].sum()==row["n"],"Wrong window")
        with np.load(t.CUT/row["name"],allow_pickle=False) as z:
            check_window(z["data"],z["close"],raw,at,row["key"][-1])
        verified+=row["n"]
    def read(name):
        with (ROOT/name).open(newline="",encoding="utf-8-sig") as file:
            return list(csv.DictReader(file))
    daily,orders=read("daily.csv"),read("orders.csv")
    totals=[0,0,0]
    for q,days in calendars.items():
        for sc in s.COSTS:
            for cap in s.CAPS:
                for kind in ("full","ex3"):
                    def subset(seq):
                        return [r for r in seq if (r["quote"],r["cost"],r["cap"],r["kind"])==(q,sc,str(cap),kind)]
                    rows=subset(daily)
                    path={r["day"]:float(r["net"]) for r in rows}
                    trades=subset(orders)
                    stats=report["groups"][q][sc][str(cap)][kind]
                    totals[0]+=len(days)
                    totals[1]+=len(trades)
                    totals[2]+=check_paths(days,stats,trades,path)
                    if kind=="full":
                        skip=sorted((d for d in path if path[d]>0),key=path.get,reverse=True)[:3]
                    else:
                        m.check(stats["omitted"]==skip,"Incorrect exclusion")
    m.check(totals==[len(daily),len(orders),report["checked"]],"Wrong coverage")
    result=dict(verified=verified,totals=totals,source=m.digest(ROOT/"result.json"),audit=m.digest(m.BASE/"audit156.py"))
    m.atomic(ROOT/"audit.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    m.lower_priority()
    run()
