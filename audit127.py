"""Replay decisions from cumulative ladder lookups instead of individual consumption."""
from copy import copy
import csv
import json
import numpy as np
import score127 as s
from score127 import z,check,m,r,ROOT,PRIMARY,ARMS


def acquire(side,begin,end,cap,share):
    ladder=copy(side)
    ladder.boundaries=np.searchsorted(side.times,[begin,end])
    return ladder.take(0,1,cap,share)


def verify(book,at,tick,rule,output):
    share,slip,buy,sell=rule.rates()
    begin=(tick if rule.clock=="tick" else (at+5)*z.UNIT)+rule.delay*10**6
    end=begin+60*10**6
    boundary=(begin//z.UNIT+1)*z.UNIT
    initial=acquire(book.buy,begin,boundary,z.TICKET/buy,share)
    decision=at+60
    risk=False
    if initial.used>0 and book.close[boundary//z.UNIT-1]<=float(initial.used)/float(initial.got)*(1-z.STOP):
        decision=boundary//z.UNIT
        risk=True
        end=boundary
    fill=acquire(book.buy,begin,end,z.TICKET/buy,share)
    if not fill.used:
        m.check(output is None,"False buy")
        return
    spent,qty=float(fill.used),float(fill.got)
    first=int(fill.first_us)//z.UNIT
    if not risk:
        candidates=np.flatnonzero(book.close[first:decision]<=spent/qty*(1-z.STOP))
        # The first partial minute uses only fills captured by that close.
        if boundary<end and first==boundary//z.UNIT-1:
            candidates=candidates[candidates>0]
        if len(candidates):
            decision=first+int(candidates[0])+1
            risk=True
    sale=decision*z.UNIT+rule.exit_delay*z.SEC
    side=copy(book.sell)
    side.boundaries=side.boundaries.copy()
    side.boundaries[sale//z.UNIT]=np.searchsorted(side.times,sale)
    out=side.take(sale//z.UNIT,1440,qty,share)
    last=1439 if float(out.used)<qty*(1-1e-12) else int(out.last_us)//z.UNIT
    tx,details=output
    m.check((first,decision,last,risk)==(tx.start,tx.trigger,tx.last,tx.reason=="risk"),"Execution clock")
    m.check(tuple(int(x) for x in (fill.first_us,fill.last_us,sale,out.first_us,out.last_us))==details,
            "Transaction mismatch")
    net=float(out.got)*sell-spent*buy
    for a,b in ((spent*buy,tx.paid),(qty,tx.qty),(net,tx.net)):
        check.match(a,b)
    marks=book.close[first:last+1]*qty*sell-spent*buy
    if first==boundary//z.UNIT-1:
        marks[0]=book.close[first]*float(initial.got)*sell-float(initial.used)*buy
    j=sale//z.UNIT
    if last>j:
        sold=side.take(j,np.arange(j+1,last+1),qty,share)
        marks[j-first:-1]=(sold.got+(qty-sold.used)*book.close[j:last])*sell-spent*buy
    marks[-1]=net
    np.testing.assert_allclose(marks,tx.marks,atol=1e-7,rtol=0.)


def run():
    report=r.ready94.load(ROOT/"result.json")
    m.check(report["code"]==s.version() and all(m.digest(ROOT/k)==h for k,h in report["files"].items()),
            "Changed scores")
    with (ROOT/"alternatives.csv").open(newline="") as stream:
        rows={(row["arm"],row["day"],row["asset"]):row for row in csv.DictReader(stream)}
    with (ROOT/"daily.csv").open(newline="") as stream:
        daily={(row["window"],row["arm"],row["sample"],row["day"]):float(row["net"])
               for row in csv.DictReader(stream)}
    cache={k:{} for k in ARMS}
    n=0
    for day,asset,book,at,tick in z.selected():
        for key,rule in ARMS.items():
            output=z.execute(book,at,tick,rule)
            verify(book,at,tick,rule,output)
            row=rows.pop((key,day,asset))
            tx=output[0] if output else None
            m.check((tx is not None)==bool(row["net"]) and int(row["tick_us"])==tick,"Journal drift")
            check.match(float(row["net"] or 0),tx.net if tx else 0.)
            cache[key].setdefault(day,[]).append((asset,at,tx))
            n+=1
    count=0
    for window,days in z.WINDOWS.items():
        for key in ARMS:
            item=report["periods"][window]["arms"][key]
            for sample,skip in (("all",()),("ex3",item["removed"])):
                stats,path,_=r.account(days,cache[key],skip)
                s.same(stats,item[sample])
                for day,net in path.items():
                    check.match(net,daily.pop((window,key,sample,day)))
                count+=1
    m.check(not rows and not daily,"Extra records")
    delta={}
    for day in cache[PRIMARY]:
        def net(key):
            return sum(tx.net for _,_,tx in cache[key][day] if tx is not None)
        delta[day]=net(PRIMARY)-net("grid_60_60")
    key=max(delta,key=lambda day:abs(delta[day]))
    result=dict(checked=n,accounts=count,helped=sum(v>0 for v in delta.values()),days=len(delta),
                largest=key,difference=delta[key],remaining=sum(delta.values())-delta[key],
                source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit127.py"))
    m.atomic(ROOT/"audit.json",json.dumps(result,indent=2,allow_nan=False))
    print(result)


if __name__=="__main__":
    m.lower_priority()
    run()
