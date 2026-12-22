"""One shared allowance per print. No new exchange connection or overnight inventory."""
from decimal import Decimal
from types import SimpleNamespace
import numpy as np
from ceiling136 import m,a,ROOT as SOURCE,e,c,RULES,MIN,FEE,match,Fill,take,inputs
import volume136 as volume

ROOT=m.BASE/"reports/split137"
SIZES=dict(split=1000,base=500,full=1000,rising=1000)


def acceptable(px,limit,slip):
    prices=px*(1+slip)
    ok=prices<=limit
    for i in np.flatnonzero(abs(prices-limit)<=4*np.spacing(limit)):
        ok[i]=Decimal(str(px[i]))*(1+Decimal(str(slip)))<=Decimal(str(limit))
    return ok


class Slice:
    def __init__(self,data,limit,slip,arm):
        m.check(arm in ("split","rising"),"Wrong side")
        self.data=data
        ok=acceptable(data[:,0],limit,slip)
        self.accept=ok if arm=="split" else ~ok

    def pieces(self,budget,share):
        # Cumulative integer quote units avoid drift before the first crossing print.
        quote=np.rint(self.data[:,2]*1e8).astype(np.int64)
        available=quote*(share/1e8)
        prior=(np.cumsum(quote)-quote)*(share/1e8)
        half=budget/2
        base=np.clip(half-prior,0.,available)
        extra=np.where(self.accept,available-base,0.)
        extra=np.clip(half-(np.cumsum(extra)-extra),0.,extra)
        return base,extra

    def take(self,start,end,budget,share):
        m.check(end==start+1 and (self.data[:,3]//MIN==start).all(),"Wrong slice")
        base,extra=self.pieces(budget,share)
        total=base+extra
        ix=np.flatnonzero(total>1e-12)
        if not len(ix):
            return Fill(0.,0.,-1,-1)
        qty=float(np.sum(total*self.data[:,1]/self.data[:,2]))
        return Fill(min(budget,float(total.sum())),qty,int(self.data[ix[0],3]),int(self.data[ix[-1],3]))


def verify(book,cap,rule,arm,key,x,models,data,tx):
    rate=(1+FEE)*(1+rule.slip)
    left=more=cap/2/rate
    base=added=qty=0.
    times=[]
    limit=Decimal(str(book.close[key[1]-1]))
    for px,amount,quote,us in data:
        allowance=quote*rule.share
        first=min(allowance,left)
        left-=first
        room=allowance-first
        eligible=Decimal(str(px))*(1+Decimal(str(rule.slip)))<=limit
        second=min(room,more) if (arm=="split")==eligible else 0.
        more-=second
        m.check(first+second<=allowance+1e-10 and (not second or left<1e-8),"Double use")
        if first+second>1e-12:
            times.append(int(us))
        qty+=(first+second)*amount/quote
        base+=first
        added+=second
    if not times:
        m.check(tx is None,"Phantom order")
        return
    m.check(tx and (tx.buy_first,tx.buy_last)==(times[0],times[-1]),"Time mismatch")
    price=(base+added)/qty
    match(price,tx.price)
    match(qty,tx.qty)
    match((base+added)*rate,tx.paid)
    m.check(added*rate<=cap/2+1e-7 and base*rate<=cap/2+1e-7,"Cap exceeded")
    at=key[1]
    first=at+rule.sale
    trigger=at+60
    reason="hour"
    for i in range(first,trigger):
        if book.close[i]<=price*(1-e.o.f.PLAN["stop"]):
            trigger,reason=i+1,"risk"
            break
        age=i+1-at
        if age in e.l.AGES:
            params=models[str(age)]["delta"]
            features=x[(*key,age)].tolist()
            features.append(float(np.float32(book.close[i]/price-1))/features[0])
            gain=params["coef"][0]+sum(c*(v-mu)/sd for c,v,mu,sd in
                     zip(params["coef"][1:],features,params["mean"],params["sd"],strict=True))
            if gain>0:
                trigger,reason=i+1,"learned"
                break
    sale=trigger+rule.sale
    sold,got,prints,partial=take(book.sell,sale*MIN,1440*MIN,qty,rule.share)
    last=1439 if sold<qty*(1-1e-12) else prints[-1]//MIN
    m.check((tx.first,tx.trigger,tx.reason,tx.sale,tx.last)==(first,trigger,reason,sale,last),"Wrong exit")
    match(tx.net,got*(1-rule.slip)*(1-FEE)-(base+added)*rate)
    used=received=0.
    for i in range(first,last):
        used,received=partial.get(i,(used,received))
        match(tx.marks[i-first],((qty-used)*book.close[i]+received)*(1-rule.slip)*(1-FEE)-tx.paid)


def trade(book,cap,rule,arm,key,x,models,data):
    if arm in ("full","base"):
        return e.checked(book,cap,rule,"learned",key,x,models)
    side=Slice(data,book.close[key[1]-1],rule.slip,arm)
    tmp=SimpleNamespace(buy=side,sell=book.sell,close=book.close)
    tx=e.execute(tmp,cap,rule,"learned",key,x,models)
    verify(book,cap,rule,arm,key,x,models,data,tx)
    return tx
