"""Larger simulated trades, with the frozen 134 seller and the 111 liquidity rules."""
import numpy as np
import check108 as check
import capacity111 as capacity
import score134 as prior
from capacity111 import z,m,a,SIZES,RULES,q,o,r,match
from size111 import MIN,FEE
from replay134 import l

ROOT=m.BASE/"reports/size135"
ARMS=("learned","hour","ten")


def decision(name,key,x,models,book,price,rule):
    t=key[1]
    m.check(name in ARMS and price>0,"Invalid decision")
    for minute in range(t+rule.sale+1,t+61):
        mark=book.close[minute-1]
        if mark<=price*(1-o.f.PLAN["stop"]):
            return minute,"risk"
        age=minute-t
        if age==60:
            return minute,"hour"
        if age%5:
            continue
        if name=="ten" and age==10:
            return minute,"ten"
        if name=="learned":
            held=float(np.float32(mark/price-1))
            delta,_,_=l.decision(models,age,x[(*key,age)],held)
            if delta>0:
                return minute,"learned"
    raise ValueError("Missing sale")


def execute(book,cap,rule,name,key,x,models):
    at=key[1]
    m.check(name in ARMS and 20<=at<=1335 and at%5==0 and rule in RULES.values()
            and o.f.PLAN["minimum_submitted"]<=cap<=max(SIZES),"Unknown order")
    first=at+rule.sale
    buy=(1+FEE)*(1+rule.slip)
    sell=(1-FEE)*(1-rule.slip)
    src=book.buy.take(first,first+1,cap/buy,rule.share)
    if not src.used:
        return None
    spent,qty=float(src.used),float(src.got)
    paid=min(cap,spent*buy)
    px=spent/qty
    trigger,reason=decision(name,key,x,models,book,px,rule)
    sale=trigger+rule.sale
    dst=book.sell.take(sale,1440,qty,rule.share)
    left=max(0.,qty-float(dst.used))
    if left<=qty*1e-12:
        left=0.
    last=1439 if left else int(dst.last_us)//MIN
    m.check(first<trigger<=at+60 and trigger<sale<=last<1440,"Invalid clock")
    marks=book.close[first:last+1]*qty*sell-paid
    if last>sale:
        through=book.sell.take(sale,np.arange(sale+1,last+1),qty,rule.share)
        marks[sale-first:-1]=(through.got+(qty-through.used)*book.close[sale:last])*sell-paid
    got=float(dst.got)
    net=got*sell-paid
    marks[-1]=net
    fees=FEE*(spent*(1+rule.slip)+got*(1-rule.slip))
    slip=rule.slip*(spent+got)
    return q.Trade(first,trigger,sale,last,reason,paid,qty,px,left,got-spent,
                   fees,slip,net,int(src.first_us),int(src.last_us),int(dst.first_us),int(dst.last_us),marks,[])


def verify(book,cap,rule,name,key,x,models,tx):
    at=key[1]
    first=at+rule.sale
    spent,qty,buys,_=check.take(book.buy,first*MIN,(first+1)*MIN,cap/((1+FEE)*(1+rule.slip)),rule.share)
    if not buys:
        m.check(tx is None,"Phantom trade")
        return
    m.check(tx is not None,"Missing trade")
    price=spent/qty
    requested,reason=(at+10,"ten") if name=="ten" else (at+60,"hour")
    risk=np.flatnonzero(book.close[first:at+60]<=price*(1-o.f.PLAN["stop"]))
    if risk.size and first+int(risk[0])+1<=requested:
        requested,reason=first+int(risk[0])+1,"risk"
    if name=="learned":
        for age in l.AGES:
            if at+age>=requested:
                break
            v=models[str(age)]["delta"]
            features=x[(*key,age)].tolist()
            features.append(float(np.float32(book.close[at+age-1]/price-1))/features[0])
            gain=v["coef"][0]+sum(c*(val-mu)/sd for c,val,mu,sd in
                    zip(v["coef"][1:],features,v["mean"],v["sd"],strict=True))
            if gain>0:
                requested,reason=at+age,"learned"
                break
    sale=requested+rule.sale
    sold,got,sells,partial=check.take(book.sell,sale*MIN,1440*MIN,qty,rule.share)
    left=qty-sold if sold<qty*(1-1e-12) else 0.
    last=1439 if left else sells[-1]//MIN
    m.check((tx.first,tx.trigger,tx.reason,tx.sale,tx.last)==(first,requested,reason,sale,last),"Wrong exit")
    m.check((tx.buy_first,tx.buy_last,tx.sell_first,tx.sell_last)==
          (buys[0],buys[-1],sells[0] if sells else -1,sells[-1] if sells else -1),"Wrong prints")
    paid=spent*(1+rule.slip)*(1+FEE)
    fees=FEE*(spent*(1+rule.slip)+got*(1-rule.slip))
    slip=rule.slip*(spent+got)
    net=got-spent-fees-slip
    for field,value in dict(price=price,paid=paid,qty=qty,left=left,gross=got-spent,net=net,fees=fees,slip=slip).items():
        match(getattr(tx,field),value)
    used=received=0.
    marks=[]
    for i in range(first,last):
        if i in partial:
            used,received=partial[i]
        marks.append(((qty-used)*book.close[i]+received)*(1-rule.slip)*(1-FEE)-paid)
    np.testing.assert_allclose(tx.marks,marks+[net],atol=1e-7,rtol=0.)


def checked(book,cap,rule,name,key,x,models):
    tx=execute(book,cap,rule,name,key,x,models)
    verify(book,cap,rule,name,key,x,models,tx)
    return tx


def inputs():
    schedule,x,models,early,files=prior.r.inputs()
    blocks={w:{d:dict(signal=None) for d in days} for w,days in prior.WINDOWS.items()}
    books={}
    for day,entries in schedule.items():
        if "broad3" not in entries:
            continue
        minute,k=entries["broad3"]
        asset=m.ASSETS[k]
        if day in blocks["old_usdc"]:
            f=prior.r.f
            file=f.path(day,asset)
            book=f.tape.read(file,day,asset,early[file.name])
        else:
            book=r.tape.read(day,asset,files)
        books[day]=(book,(day,minute,asset))
        for events in blocks.values():
            if day in events:
                events[day]["signal"]=dict(immediate=minute,asset=asset)
    m.check(len(books)==55,"Different event set")
    return blocks,books,x,models
