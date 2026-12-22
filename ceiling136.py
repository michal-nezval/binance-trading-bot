"""Bounded participation proxy, then the unchanged trained 135 seller."""
from decimal import Decimal
from types import SimpleNamespace
import csv
import numpy as np
from prices136 import m,a,ROOT,e,c,version
from execution135 import MIN,FEE,RULES,match
from fills93 import Ladder,Fill
from check108 import take

BUDGET=500
ARMS=("cap","regular","gate","worst")


def inputs():
    data=a.ready94.load(ROOT/"input.json")
    path=ROOT/"windows.csv"
    m.check(data["code"]==version() and data["sha"]==m.digest(ROOT/"prints.npz")
            and data["windows"]==m.digest(path),"Wrong windows")
    blocks,books,x,models=e.inputs()
    arrays={}
    with path.open(newline="") as src,np.load(ROOT/"prints.npz",allow_pickle=False) as z:
        for row in csv.DictReader(src):
            day=row["day"]
            book,key=books[day]
            t=key[1]
            delay=int(row["delay"])
            data=z[day+"_"+str(delay)]
            m.check((t,key[2])==(int(row["minute"]),row["asset"]) and len(data)==int(row["buys"]) and
                    float(row["limit"])==book.close[t-1] and float(row["arrival"])==book.close[t+delay-1] and
                    (data[:,3]//MIN==t+delay).all(),"Window mismatch")
            arrays[day,delay]=data
    m.check(len(arrays)==len(books)*2,"Missing prints")
    return blocks,books,x,models,arrays


def eligible(data,limit,slip):
    v=data[:,0]*(1+slip)
    ok=v<=limit
    for i in np.flatnonzero(abs(v-limit)<=4*np.spacing(limit)):
        ok[i]=Decimal(str(data[i,0]))*(1+Decimal(str(slip)))<=Decimal(str(limit))
    return data[ok]


class Worst:
    def __init__(self,data,ceiling):
        self.price=ceiling
        self.side=Ladder(data[:,3],data[:,1],data[:,2])

    def take(self,start,end,amount,share):
        f=self.side.take(start,end,amount/self.price,share)
        return Fill(min(amount,float(f.used)*self.price),float(f.used),f.first_us,f.last_us)


def execute(book,cap,rule,arm,key,x,models,data):
    m.check(arm in ARMS and rule in RULES.values(),"Unknown arm")
    t=key[1]
    limit=book.close[t-1]
    if arm=="gate" and book.close[t+rule.sale-1]>limit:
        return None
    if arm in ("regular","gate"):
        return e.checked(book,cap,rule,"learned",key,x,models)
    selected=eligible(data,limit,rule.slip)
    if arm=="cap":
        side=Ladder(selected[:,3],selected[:,2],selected[:,1])
    else:
        side=Worst(selected,limit/(1+rule.slip))
    tmp=SimpleNamespace(buy=side,sell=book.sell,close=book.close)
    tx=e.execute(tmp,cap,rule,"learned",key,x,models)
    if arm=="cap":
        e.verify(tmp,cap,rule,"learned",key,x,models,tx)
    return tx


def validate(book,cap,rule,arm,key,x,models,data,tx):
    minute=key[1]+rule.sale
    limit=book.close[key[1]-1]
    if arm=="gate" and book.close[minute-1]>limit:
        m.check(tx is None,"Gate violation")
        return
    if arm in ("gate","regular"):
        return
    budget=cap/((1+FEE)*(1+rule.slip))
    spent=qty=0.
    ceiling=Decimal(str(limit))/(1+Decimal(str(rule.slip)))
    times=[]
    for px,base,quote,us in data:
        if Decimal(str(px))>ceiling:
            continue
        rate=quote/base if arm=="cap" else float(ceiling)
        amount=base*rule.share*rate
        remaining=budget-spent
        piece=min(remaining,amount)
        spent+=piece
        qty+=piece/rate
        times.append(int(us))
        if amount>=remaining or spent>=budget:
            break
    if not times:
        m.check(tx is None,"Missing price eligibility")
        return
    m.check(tx and (tx.buy_first,tx.buy_last)==(times[0],times[-1]),"Wrong fill")
    match(tx.paid,spent*(1+FEE)*(1+rule.slip))
    match(tx.qty,qty)
    match(tx.price,spent/qty)
    m.check(tx.price*(1+rule.slip)<=limit*(1+1e-8),"Paid above cap")
    if arm=="cap":
        return
    trigger=key[1]+60
    reason="hour"
    for j in range(minute,trigger):
        if book.close[j]<=float(ceiling)*(1-e.o.f.PLAN["stop"]):
            trigger,reason=j+1,"risk"
            break
        age=j+1-key[1]
        if age in e.l.AGES:
            coef=models[str(age)]["delta"]
            v=x[(*key,age)].tolist()
            v.append(float(np.float32(book.close[j]/float(ceiling)-1))/v[0])
            gain=coef["coef"][0]+sum(w*(f-mu)/sd for w,f,mu,sd in
                 zip(coef["coef"][1:],v,coef["mean"],coef["sd"],strict=True))
            if gain>0:
                trigger,reason=j+1,"learned"
                break
    sale=trigger+rule.sale
    sold,got,prints,partial=take(book.sell,sale*MIN,1440*MIN,qty,rule.share)
    last=1439 if sold<qty*(1-1e-12) else prints[-1]//MIN
    m.check((tx.trigger,tx.reason,tx.sale,tx.last)==(trigger,reason,sale,last),"Wrong exit")
    match(tx.net,got*(1-rule.slip)*(1-FEE)-tx.paid)
    used=received=0.
    for j in range(minute,last):
        used,received=partial.get(j,(used,received))
        match(tx.marks[j-minute],((qty-used)*book.close[j]+received)*(1-rule.slip)*(1-FEE)-tx.paid)


def checked(book,cap,rule,arm,key,x,models,data):
    tx=execute(book,cap,rule,arm,key,x,models,data)
    validate(book,cap,rule,arm,key,x,models,data,tx)
    return tx
