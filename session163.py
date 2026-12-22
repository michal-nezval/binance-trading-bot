"""Same-day exit with a common clock, actual side-specific tape and synchronized equity."""
from functools import lru_cache
import math
import numpy as np
import execution135 as e
import fills141 as direct
import old122
import leaders163 as a
from leaders163 import m,LOAD,ROOT,WINDOWS

ENTRY=15
EXIT=1395
ARMS=("leaders","btc")


def version():
    return dict(a.version(),**{k:m.digest(m.BASE/k) for k in ("old122.py","session163.py",
        "reports/leaders163/archives.json","reports/leaders163/signals.json","fills141.py",
        "size111.py","performance95.py","account95.py","execution135.py","execution108.py")})


def read():
    info=LOAD(ROOT/"signals.json")
    files=LOAD(ROOT/"archives.json")
    m.check(info["code"]==a.version() and files["source"]==m.digest(ROOT/"signals.json"),"Selection drift")
    jobs=a.jobs(info["signals"])
    m.check(jobs==[(d,k) for d,k,*_ in files["records"]],"Archive list")
    prior={(d,k):dict(day=d,asset=k,digest=sha,path=path) for d,k,sha,size,path in files["records"]}
    candles=LOAD(a.h.archive.ROOT/"signals.json")["archives"]
    manifest=e.r.tape.manifest()
    @lru_cache(4)
    def market(d,k):
        if (d,k) in prior:
            return old122.load(prior[d,k],candles)[1]
        return e.r.tape.read(d,k,manifest)
    return info["signals"],market


def trade(book,cap,rule):
    first=ENTRY+rule.sale
    buy=(1+e.FEE)*(1+rule.slip)
    sell=(1-e.FEE)*(1-rule.slip)
    spent,qty,buys,_=direct.take(book.buy,first*e.MIN,(first+1)*e.MIN,cap/buy,rule.share)
    other=book.buy.take(first,first+1,cap/buy,rule.share)
    e.match(other.used,spent)
    e.match(other.got,qty)
    if not buys:
        return None
    paid=min(cap,spent*buy)
    price=spent/qty
    stops=np.flatnonzero(book.close[first:EXIT]<=price*.97)
    trigger=first+int(stops[0])+1 if len(stops) else EXIT
    sale=trigger+rule.sale
    sold,got,sells,partial=direct.take(book.sell,sale*e.MIN,1440*e.MIN,qty,rule.share)
    other=book.sell.take(sale,1440,qty,rule.share)
    e.match(other.used,sold)
    e.match(other.got,got)
    left=qty-sold if sold<qty*(1-1e-12) else 0.
    last=1439 if left else sells[-1]//e.MIN
    net=got*sell-paid
    marks=book.close[first:last+1]*qty*sell-paid
    used=received=0.
    for j in range(sale,last):
        if j in partial:
            used,received=partial[j]
        marks[j-first]=(received+(qty-used)*book.close[j])*sell-paid
    marks[-1]=net
    fees=e.FEE*(spent*(1+rule.slip)+got*(1-rule.slip))
    slip=rule.slip*(spent+got)
    e.match(net,got-spent-fees-slip)
    m.check(first<trigger<=EXIT and trigger<sale<=last<=1439 and 0<paid<=cap,"Wrong clock or cost")
    return e.q.Trade(first,trigger,sale,last,"risk" if len(stops) else "time",paid,qty,price,left,
                     got-spent,fees,slip,net,buys[0],buys[-1],sells[0] if sells else -1,sells[-1] if sells else -1,marks,[])


def assets(arm,group):
    m.check(arm in ARMS and 1<=len(group)<=2 and len(set(group))==len(group),"Invalid picks")
    return group if arm=="leaders" else ["BTC"]


def apply(acc,d,picks,fetch):
    acc.daily[d]=0.
    if d not in picks or d in acc.excluded or acc.halt:
        return
    names=assets(acc.arm,picks[d])
    budget=min(2000,acc.cash*.2)/len(names)
    changes=np.zeros(1440)
    held=[]
    for k in names:
        tx=fetch(d,k,budget,acc.scenario)
        acc.orders.append((d,ENTRY,k,1.,0.,0.,budget,bool(tx),tx.net if tx else 0.))
        if tx:
            held.append(tx)
            acc.ledger.append((d,ENTRY,k,budget,tx))
            changes[tx.first:tx.last+1]+=np.diff(np.r_[0.,tx.marks])
    m.check(sum(v.paid for v in held)<=acc.cash,"Overdrawn")
    curve=acc.cash+np.cumsum(changes)
    peaks=np.maximum.accumulate(np.maximum(acc.peak,curve))
    acc.peak=float(peaks[-1])
    acc.drawdown=max(acc.drawdown,float((1-curve/peaks).max()))
    acc.daily[d]=math.fsum(tx.net for tx in held)
    acc.cash+=acc.daily[d]
    e.match(acc.cash,curve[-1])
    if any(v.left for v in held):
        acc.halt="inventory "+d
    elif acc.drawdown>=.02:
        acc.halt="drawdown "+d
