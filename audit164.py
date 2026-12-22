"""Reconcile exported fills, reservations, omissions and daily totals."""
from collections import defaultdict
import csv
import json
from score164 import ROOT,LOAD,e,m,WINDOWS,version


def run():
    data=LOAD(ROOT/"result.json")
    m.check(data["code"]==version(),"Version")
    def read(name):
        p=ROOT/(name+".csv")
        m.check(m.digest(p)==data["files"][p.name],"File")
        out=defaultdict(list)
        with p.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                out[tuple(row[k] for k in ("window","cost","arm","tag"))].append(row)
        return out
    daily,orders,decisions=map(read,("daily","orders","decisions"))
    m.check(daily.keys()==orders.keys()==decisions.keys() and len(daily)==96,"Accounts")
    for key,rows in daily.items():
        w,cost,arm,tag=key
        stats=data["groups"][w][cost][arm][tag]
        m.check([r["day"] for r in rows]==list(WINDOWS[w]),"Dates")
        omit=[]
        if tag=="ex3":
            original=daily[w,cost,arm,"standard"]
            omit=[r["day"] for r in sorted(original,key=lambda x:-float(x["net"]))[:3]]
        if tag=="without_oct10":
            omit=["2025-10-10"]
        m.check(set(omit)==set(stats["omitted"]),"Omissions")
        total=defaultdict(float)
        active={}
        shock={}
        for r in orders[key]:
            d,t,k=r["day"],int(r["minute"]),r["asset"]
            cap=float(r["cap"])
            m.check(d in WINDOWS[w] and d not in omit and 0<=float(r["paid"])<=cap,"Budget")
            if t!=15:
                m.check(20<=t<=1335 and d not in shock,"Clock")
                shock[d]=(t,k,cap)
            if int(r["filled"]):
                first,last=int(r["first"]),int(r["last"])
                m.check(first==t+e.RULES[cost].sale and first<=last<1440 and active.get((d,k),-1)<t,"Overlap")
                active[d,k]=last
            else:
                e.match(float(r["net"]),0.)
            total[d]+=float(r["net"])
        for r in decisions[key]:
            if float(r["cap"]):
                m.check(shock.pop(r["day"])==(int(r["minute"]),r["asset"],float(r["cap"])),"Missing order")
        m.check(not shock,"Extra order")
        for r in rows:
            e.match(float(r["net"]),total[r["day"]])
        e.match(sum(total.values()),stats["net"])
    audit=dict(source=m.digest(ROOT/"result.json"),verified=len(daily),orders=sum(map(len,orders.values())))
    m.atomic(ROOT/"audit.json",json.dumps(audit,indent=2))
    print(audit)
    for arm,values in data["groups"]["combined"]["normal"].items():
        print(arm,values["standard"],values["without_oct10"]["net"])


if __name__=="__main__":
    run()
