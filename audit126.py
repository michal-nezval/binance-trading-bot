"""Cross-check fills against cumulative volume. Separate reaction delay from signal availability."""
import csv
import json
import numpy as np
import score126 as s
import rest126 as r
from rest126 import ROOT,m,o,SCENARIOS,METHODS,WINDOWS,STEP,UNIT,TICKET,STOP,check
from performance95 import bootstrap


def verify(book,event,sc,method,tx):
    at,minute,price,n,first,last,amount=event
    delay,share,buy,sell=r.rates(sc)
    if method=="limit":
        # Quote quantity in the archived tape is in 1e-8 units. True prices are
        # retained from raw trade rows by through126. Bound any rounding ambiguities.
        side=book.sell
        lo,hi=side.boundaries[minute:minute+2]
        base=np.diff(side.amount[lo:hi+1])
        quote=np.diff(side.other[lo:hi+1])
        certain=quote+2.<price*base
        possible=quote-2.<price*base
        m.check(certain.sum()<=n<=possible.sum() and base[certain].sum()<=amount<=base[possible].sum(),
                "Bad trade-through size")
        m.check(first in side.times[lo:hi][possible] and last in side.times[lo:hi][possible],"Wrong timestamps")
        spent=min(TICKET/buy,price*amount*(1. if sc=="full" else share)*1e-8)
        qty=spent/price
        start=minute
    else:
        start=at+STEP+delay
        fill=book.buy.take(start,start+1,TICKET/buy,share)
        qty,spent=float(fill.got),float(fill.used)
        if not qty:
            m.check(tx is None,"Misreported miss")
            return
        price=spent/qty
    m.check(tx is not None,"Unreported trade")
    trigger=at+60
    for i in range(start,trigger):
        if book.close[i]<=price*(1-STOP):
            trigger=i+1
            break
    sale=trigger+delay
    m.check((tx.start,tx.trigger,tx.sale)==(start,trigger,sale),"Unexpected clock")
    out=book.sell.take(sale,1440,qty,share)
    end=1439 if qty-float(out.used)>qty*1e-12 else int(out.last_us)//UNIT
    m.check(tx.last==end,"Incorrect duration")
    for x,y in ((tx.paid,spent*buy),(tx.qty,qty),(tx.net,float(out.got)*sell-spent*buy)):
        check.match(x,y)
    marks=book.close[start:end+1]*qty*sell-spent*buy
    if end>sale:
        progress=book.sell.take(sale,np.arange(sale+1,end+1),qty,share)
        marks[sale-start:-1]=(progress.got+(qty-progress.used)*book.close[sale:end])*sell-spent*buy
    marks[-1]=float(out.got)*sell-spent*buy
    np.testing.assert_allclose(marks,tx.marks,atol=1e-7,rtol=1e-10)


def run():
    report=r.ready94.load(ROOT/"result.json")
    m.check(report["code"]==s.version() and
            all(m.digest(ROOT/k)==v for k,v in report["files"].items()),"Wrong evidence")
    info=r.ready94.load(ROOT/"events.json")
    files=r.tape.manifest()
    cache={(sc,method):{} for sc in SCENARIOS for method in METHODS}
    frozen={}
    count=0
    with (ROOT/"alternatives.csv").open(newline="") as src:
        journal={(x["scenario"],x["method"],x["day"],x["asset"]):x for x in csv.DictReader(src)}
    for row in info["results"]:
        day,asset,events=row["day"],row["asset"],row["events"]
        book=r.tape.read(day,asset,files)
        for sc in SCENARIOS:
            delay=r.rates(sc)[0]
            eligible=[e for e in events if e[1]-e[0]>=delay and (sc=="full" or book.close[e[0]+delay-1]>e[2])]
            if not eligible:
                continue
            event=min(eligible,key=lambda v:v[1])
            for method in METHODS:
                tx=r.execute(book,event,sc,method)
                verify(book,event,sc,method,tx)
                prev=journal.pop((sc,method,day,asset))
                m.check(int(prev["at"])==event[0] and (tx is None)==(not prev["net"]),"Different fill")
                if tx is not None:
                    check.match(tx.net,float(prev["net"]))
                cache[sc,method].setdefault(day,[]).append((asset,event[0],tx))
                count+=1
            if sc=="normal":
                tx=r.execute(book,event,"late","react")
                verify(book,event,"late","react",tx)
                frozen.setdefault(day,[]).append((asset,event[0],tx))
    m.check(not journal,"Unmatched fills")
    comparison={}
    for window,days in WINDOWS.items():
        stats=report["periods"][window]["scenarios"]
        for sc in SCENARIOS:
            for method in METHODS:
                original=stats[sc]["methods"][method]
                for sample,omit in (("all",()),("ex3",original["omitted"])):
                    got,_,_=r.account(days,cache[sc,method],omit)
                    m.check(original[sample]==got,"Balance mismatch")
        fixed,pnl,_=r.account(days,frozen)
        original,base,_=r.account(days,cache["normal","react"])
        later,_,_=r.account(days,cache["late","react"])
        skip=sorted(pnl,key=pnl.get,reverse=True)[:3]
        alt,_,_=r.account(days,frozen,skip)
        interval=bootstrap(list(pnl.values()),list(base.values()))
        comparison[window]=dict(fixed=fixed,ex3=alt["net"],delay=fixed["net"]-original["net"],
            changed_set=later["net"]-fixed["net"],delay_bounds=interval["vs_price"],
            original_bounds=bootstrap(list(base.values()),np.zeros(len(base)))["vs_cash"])
    out=dict(checked=count,accounts=len(WINDOWS)*len(cache)*2,comparison=comparison,
             code=m.digest(m.BASE/"audit126.py"),source=m.digest(ROOT/"result.json"))
    m.atomic(ROOT/"audit.json",json.dumps(out,indent=2,allow_nan=False))
    print(count,comparison["all"])


if __name__=="__main__":
    m.lower_priority()
    run()
