"""Supplementary exact trade replay on pre-June 2025 signals. No missing-day substitution."""
import csv
import json
from zipfile import ZipFile
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import archives122 as src
from long122 import a,m,d,t,s,u,g,ROOT,HISTORY,BOUNDARY,h

o=u.o
DATES=HISTORY[:BOUNDARY]


def load(row,sha):
    day,asset=row["day"],row["asset"]
    path=src.path(day,asset)
    m.check(str(path.relative_to(m.BASE))==row["path"] and m.digest(path)==row["digest"],"Changed tape")
    raw,sig=m.candles(day,asset)
    m.check(sig==sha[h.archive.usdc28.name(asset,day[:7])],"Unverified candles")
    n=int(raw[:,6].sum())
    grid=np.zeros((1440,len(m.COLUMNS)))
    start=m.stamp(day)*1000
    data=np.empty((n,5))
    pos=0
    last=None
    with ZipFile(path) as z,z.open(path.stem+".csv") as stream:
        while True:
            batch=stream.readlines(6_000_000)
            if not batch:
                break
            x=np.loadtxt(batch,delimiter=",",usecols=range(6),converters={5:m.side},encoding="bytes",ndmin=2)
            if day<"2025-01-01":
                x[:,4]*=1000
            last=m.accumulate(grid,x,start,last)
            data[pos:pos+len(x)]=x[:,1:]
            pos+=len(x)
    m.check(n==pos and n>0,"Trade count mismatch")
    m.finalize(grid,raw,raw[0,3])
    data[:,3]-=start
    return (day,asset),o.f.Market(data,raw[:,3])


def markets(scores):
    meta=a.ready94.load(ROOT/"archives.json")
    path=ROOT/"archives.csv"
    m.check(meta["fit"]==m.digest(ROOT/"fit.json") and meta["code"]==m.digest(m.BASE/"archives122.py")
            and meta["digest"]==m.digest(path),"Wrong archives")
    with path.open(newline="") as stream:
        rows=list(csv.DictReader(stream))
    m.check([(row["day"],row["asset"]) for row in rows]==src.requests(scores),"Incomplete schedule")
    sha=a.ready94.load(h.archive.ROOT/"signals.json")["archives"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(pool.map(lambda row:load(row,sha),rows))


def replay(books,p,sc,skip=()):
    acc=s.sim.q.Account("old",sc,excluded=skip,diagnostics=False)
    mask=g.breadth(p)
    for i,day in enumerate(DATES):
        def market(k):
            return books[day,m.ASSETS[k]]
        prob=np.pad(p[i],((0,o.N-t.K),(0,0)))
        score=prob.copy()
        score[:t.K][~mask[i]]=0.
        first=len(acc.ledger)
        offset=len(acc.orders)
        acc.day(day,score,prob,np.zeros_like(prob),market,lambda k,slot,state:s.sim.hold(slot,state))
        fills={minute:tx for _,minute,_,_,tx in acc.ledger[first:]}
        for _,minute,asset,_,_,_,cap,executed,_ in acc.orders[offset:]:
            tx=fills.get(minute)
            m.check(executed==(tx is not None),"Order mismatch")
            s.verify(books[day,asset],minute,cap,sc,tx)
    return acc


def run():
    scores=src.inputs()
    books=markets(scores)
    count=sum(len(v.buy.times)+len(v.sell.times) for v in books.values())
    results={}
    orders=[]
    daily=[]
    for rule in ("calibrated","consensus"):
        p=scores[:BOUNDARY,...,t.FIELDS.index(rule)]
        scenarios={}
        for sc in o.SCENARIOS:
            acc=replay(books,p,sc)
            skip=tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3])
            alt=replay(books,p,sc,skip)
            scenarios[sc]=dict(all=acc.summary(),ex3=alt.summary(),omitted=skip,
                bounds=s.sim.perf.bootstrap(list(acc.daily.values()),np.zeros(len(DATES)))["vs_cash"])
            for name,account in (("all",acc),("ex3",alt)):
                orders.extend((rule,sc,name,*row) for row in account.orders)
                daily.extend((rule,sc,name,day,v) for day,v in account.daily.items())
        results[rule]=scenarios
        print(rule,scenarios["normal"]["all"],flush=True)
    m.save_csv(ROOT/"old_orders.csv","rule scenario sample day minute asset score rank_score prior_unused cap filled net",orders)
    m.save_csv(ROOT/"old_daily.csv","rule scenario sample day net",daily)
    report=dict(archives=len(books),trades=count,results=results,code=m.digest(m.BASE/"old122.py"),
                files={k:m.digest(ROOT/k) for k in ("old_orders.csv","old_daily.csv","archives.json")})
    m.atomic(ROOT/"old.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
