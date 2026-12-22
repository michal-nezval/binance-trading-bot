"""One ticket and one volume allowance for all risk exits, with incomplete entry checks."""
from dataclasses import dataclass
import numpy as np
import seconds127 as z
import score127 as s
import audit127
import jitter127
from seconds127 import m,o,r,UNIT,SEC,TICKET,STOP,WINDOWS,check

ROOT=m.BASE/"reports/ladder128"
ARMS=("original","size","width","thirds")
SCENARIOS=dict(normal=z.Timing("grid",60,60),thin=z.Timing("grid",60,60,True),
               late=z.Timing("grid",180,180))


def version():
    return dict(s.version(),**{k:m.digest(m.BASE/k) for k in ("plan128.json","ladder128.py",
        "audit127.py","jitter127.py","reports/seconds127/result.json","reports/seconds127/audit.json",
        "reports/seconds127/jitter.json","reports/market92/verified.json")})


def evidence():
    root=z.ROOT
    info=r.ready94.load(root/"result.json")
    audit=r.ready94.load(root/"audit.json")
    jitter=r.ready94.load(root/"jitter.json")
    m.check(info["code"]==s.version() and audit["source"]==m.digest(root/"result.json") and
        audit["code"]==m.digest(m.BASE/"audit127.py") and jitter["source"]==m.digest(root/"audit.json") and
        jitter["code"]==m.digest(m.BASE/"jitter127.py") and jitter["sha"]==m.digest(root/"jitter.csv"),
        "Bad reference")
    return info


def history():
    verified=r.ready94.load(m.OUT/"verified.json")
    m.check(verified["sources"]==m.sources(),"Unverified closes")
    data={}
    for month in sorted({d[:7] for d in m.DAYS}):
        days=[d for d in m.DAYS if d[:7]==month]
        for asset in m.ASSETS:
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==verified["files"][path.name],"Changed history")
            with np.load(path,allow_pickle=False) as src:
                m.check(src["days"].tolist()==days and tuple(src["columns"])==m.COLUMNS,"Clock mismatch")
                values=src["values"][...,m.COLUMNS.index("close")]
                for day,closes in zip(days,values,strict=True):
                    data[day,asset]=closes[-61:].copy()
    return data


def volatility(prior,current,cut):
    m.check(0<cut<1440 and len(prior)>=61,"Bad cutoff")
    trail=np.r_[prior[-61:],current[:cut]][-61:]
    m.check(len(trail)==61 and np.isfinite(trail).all() and (trail>0).all(),"Missing history")
    return float(np.linalg.norm(trail[1:]/trail[:-1]-1))


@dataclass(frozen=True)
class Policy:
    cap:float
    drops:tuple


@dataclass
class SizedTrade(r.Trade):
    cap:float


def account(days,events,omit=()):
    stats,daily,ledger=r.account(days,events,omit)
    stats["partial"]=sum(int(tx.paid<tx.cap-1e-8) for _,_,tx in ledger)
    return stats,daily,ledger


def policy(name,vol):
    m.check(name in ARMS and np.isfinite(vol) and vol>=0,"Unknown exit policy")
    width=min(.045,max(STOP,vol))
    cap=TICKET if name=="original" else min(TICKET,TICKET*STOP/width)
    drops=(STOP,) if name in ("original","size") else (width,)
    if name=="thirds":
        drops=(width*2/3,width,width*4/3)
    m.check(cap*sum(drops)/len(drops)<=TICKET*STOP+1e-10,"Risk allocation")
    return Policy(cap,drops)


def entry(book,begin,cap,share,buy,first_drop):
    end=begin+UNIT
    spent=qty=0.
    path={}
    for i in range(begin//UNIT,(end-1)//UNIT+1):
        if spent>=cap/buy:
            break
        value,amount,times,_=check.take(book.buy,max(i*UNIT,begin),min((i+1)*UNIT,end),cap/buy-spent,share)
        if times:
            spent+=value
            qty+=amount
            path[i]=(spent,qty)
        if qty and book.close[i]<=spent/qty*(1-first_drop):
            break
    return spent,qty,path


def schedule(close,start,expiry,px,drops):
    m.check(start<expiry<=len(close) and tuple(sorted(drops))==drops,"Wrong thresholds")
    levels=np.array([px*(1-d) for d in drops])
    crossed=(close[start:expiry,None]<=levels).sum(axis=1)
    reached=np.maximum.accumulate(crossed)
    changes=np.flatnonzero(reached>np.r_[0,reached[:-1]])
    times=[(start+int(j)+1,int(reached[j])) for j in changes]
    risk=bool(times)
    if reached[-1]<len(drops):
        if times and times[-1][0]==expiry:
            times.pop()
        times.append((expiry,len(drops)))
    return times,risk


def exit_fills(side,requests,total,qty,lag,share):
    # With a common lag, a newly due slice increases the open quantity. The previous
    # interval ends strictly before this one starts, even if an old slice is unfilled.
    sold=received=0.
    partial={}
    orders=[]
    for i,(minute,n) in enumerate(requests):
        start=minute+lag
        end=requests[i+1][0]+lag if i+1<len(requests) else 1440
        target=qty if n==total else qty*n/total
        m.check(0<=start<end<=1440 and sold<target,"Overlapping sales")
        amount,value,times,progress=check.take(side,start*UNIT,end*UNIT,target-sold,share)
        for t,(used,cash) in progress.items():
            m.check(t not in partial,"Reused minute")
            partial[t]=(sold+used,received+cash)
        sold+=amount
        received+=value
        orders.append((minute,n,start,end,amount,value))
    return sold,received,partial,orders


def execute(book,at,tick,rule,spec):
    share,slip,buy,sell=rule.rates()
    begin=z.start(at,tick,rule)
    m.check(rule.exit_delay%60==0 and rule.clock=="grid","Unsupported decision clock")
    spent,qty,path=entry(book,begin,spec.cap,share,buy,spec.drops[0])
    if not qty:
        return None,[]
    first=min(path)
    price=spent/qty
    requests,risk=schedule(book.close,first,at+60,price,spec.drops)
    lag=rule.exit_delay//60
    sold,got,changes,orders=exit_fills(book.sell,requests,len(spec.drops),qty,lag,share)
    left=qty-sold if sold<(1.-1e-12)*qty else 0.
    last=1439 if left else max(changes)
    paid=spent*buy
    net=got*sell-paid
    gross=got-spent
    fee=z.FEE*((1+slip)*spent+(1-slip)*got)
    reserve=slip*(spent+got)
    m.check(0<paid<=spec.cap+1e-8 and max(path)<requests[0][0] and abs(net-gross+fee+reserve)<1e-8,
            "Settlement error")
    marks=np.empty(last-first+1)
    used=received=amount=inventory=0.
    for j in range(first,last+1):
        amount,inventory=path.get(j,(amount,inventory))
        used,received=changes.get(j,(used,received))
        marks[j-first]=(received+(inventory-used)*book.close[j])*sell-amount*buy
    marks[-1]=net
    trigger=requests[0][0]
    tx=SizedTrade(at,price,first,paid,qty,trigger,"risk" if risk else "time",trigger+lag,last,left,
                  gross,fee,reserve,net,marks,spec.cap)
    return tx,orders
