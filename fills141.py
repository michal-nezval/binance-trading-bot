"""Print-by-print audit of 135 with integer accumulation on both sides."""
from bisect import bisect_left
import numpy as np
import execution135 as e
from execution135 import MIN,FEE,m,l,o,match


def take(side,begin,end,cap,share):
    lo,hi=bisect_left(side.times,begin),bisect_left(side.times,end)
    units=round(100000000/share)
    m.check(share in (.01,.005) and cap>0,"Invalid capacity")
    threshold=cap*units
    nearest=round(threshold)
    if abs(nearest-threshold)<=2*np.spacing(threshold):
        threshold=nearest
    used=got=0
    times=[]
    partial={}
    for i in range(lo,hi):
        volume=int(side.amount[i+1])-int(side.amount[i])
        value=int(side.other[i+1])-int(side.other[i])
        last=used+volume>=threshold
        if last:
            got+=value*((threshold-used)/volume)
            used=threshold
        else:
            used+=volume
            got+=value
        times.append(int(side.times[i]))
        partial[times[-1]//MIN]=(used/units,got/units)
        if last:
            break
    return used/units,got/units,times,partial


def verify(book,cap,rule,name,key,x,models,tx):
    at=key[1]
    first=at+rule.sale
    spent,qty,buys,_=take(book.buy,first*MIN,(first+1)*MIN,cap/((1+FEE)*(1+rule.slip)),rule.share)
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
    sold,got,sells,partial=take(book.sell,sale*MIN,1440*MIN,qty,rule.share)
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
    tx=e.execute(book,cap,rule,name,key,x,models)
    verify(book,cap,rule,name,key,x,models,tx)
    return tx
