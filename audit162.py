"""Independently recompute the market ratios from original trades at every selected time."""
from concurrent.futures import ProcessPoolExecutor
from zipfile import ZipFile
from collections import defaultdict
import math
import json
import numpy as np
import score162 as s
from score162 import m,a,ROOT,SEC,tape


def price(book,begin,end,which):
    base=quote=0.
    for side in which:
        ladder=getattr(book,side)
        i,j=np.searchsorted(ladder.times,[begin,end])
        x,y=(ladder.amount,ladder.other) if side=="buy" else (ladder.other,ladder.amount)
        quote+=int(x[j]-x[i])
        base+=int(y[j]-y[i])
    return quote/base if base else None


def audit_day(job):
    day,samples=job
    raw=s.LOAD(ROOT/(day+".json"))
    fx=defaultdict(list)
    targets={}
    for k in m.ASSETS:
        book=tape.read(tape.path(day,k),day,k,raw["sources"][k])
        src=m.target(day,0,k,"agg",quote="USDT")
        with ZipFile(src) as z,z.open(src.stem+".csv") as file:
            px,qty,t,side=np.loadtxt(file,delimiter=",",usecols=(1,2,5,6),converters={6:m.side},
                                     encoding="bytes",unpack=True)
        t-=m.stamp(day)*1000
        for arm,r in samples.items():
            stop=r["at"]*SEC
            if r["asset"]==k:
                bid=arm=="directional"
                active=(t>=stop-SEC)&(t<stop)&((side==1) if bid else True)
                trade=price(book,stop-SEC,stop,["buy"] if bid else ["buy","sell"])
                targets[arm]=(trade,np.average(px[active],weights=qty[active]))
            else:
                active=(t>=stop-10*SEC)&(t<stop)
                trade=price(book,stop-10*SEC,stop,["buy","sell"])
                if trade and active.any():
                    fx[arm].append(math.log(trade/np.average(px[active],weights=qty[active])))
    for arm,r in samples.items():
        c,u=targets[arm]
        m.check(len(fx[arm])>=3,"Insufficient peers")
        fair=u*math.exp(np.median(fx[arm]))
        np.testing.assert_allclose([c,u,fair,math.log(fair/c)],
                                   [r["usdc"],r["usdt"],r["fair"],r["gap"]],atol=1e-12,rtol=1e-10)
    return len(samples)


def run():
    data=s.LOAD(ROOT/"result.json")
    m.check(all(m.digest(m.BASE/k)==v for k,v in data["code"].items()),"Changed simulation")
    rows=s.verified()
    jobs=[]
    indices=set()
    for d,row in rows.items():
        events={arm:v["event"] for arm,v in row["summary"].items() if v["event"]}
        if events:
            jobs.append((d,events))
            indices.update((d,arm,lag) for arm in events for lag in s.LATENCIES)
    with ProcessPoolExecutor(4,initializer=m.lower_priority) as pool:
        n=sum(pool.map(audit_day,jobs))
    for row in data["orders"]:
        indices.remove((row["day"],row["arm"],row["delay"]))
        if row["filled"]:
            m.check(row["survived"]==(row["edge_bp"]>0) and 0<row["paid"]<=500+1e-7,"Invalid entry")
        else:
            m.check(row["paid"]==row["net"]==0 and not row["survived"],"Phantom fill")
    m.check(not indices and len(data["orders"])==n*len(s.LATENCIES),"Incomplete sample")
    result=dict(source=m.digest(ROOT/"result.json"),audit=m.digest(m.BASE/"audit162.py"),
                checks=n,days=len(jobs),orders=len(data["orders"]))
    m.atomic(ROOT/"audit.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    m.lower_priority()
    run()
