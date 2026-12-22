"""Reprice every eligible USDC hour-long order on verified individual transactions."""
import json
import numpy as np
import direction98 as d
import tape100 as tape
import fills141 as audit
from fills141 import e,m

ROOT=m.BASE/"reports/hour151"
DAYS=d.a.DAYS
CLOCK=np.arange(20,1336,5)
SHAPE=(len(DAYS),len(CLOCK),len(m.ASSETS))
CAP=500.
DELAY,SHARE,BUY,SELL=d.o.f.rates("normal")
RULE=e.RULES["normal"]


def version():
    return dict(d.version(),**{k:m.digest(m.BASE/k) for k in ("labels151.py","plan151.json",
        "execution135.py","fills141.py","size111.py","tape100.py","reports/tape100/manifest.json",
        "reports/tape95/manifest.json","reports/book94/ready.json")})


def label(book):
    start=CLOCK+DELAY
    buys=book.buy.take(start,start+1,CAP/BUY,SHARE)
    price=np.divide(buys.used,buys.got,out=np.zeros_like(buys.used),where=buys.got>0)
    indices=start[:,None]+np.arange(60-DELAY)
    stops=book.close[indices]<=price[:,None]*(1-d.o.f.PLAN["stop"])
    trigger=np.where(stops.any(1),start+stops.argmax(1)+1,CLOCK+60)
    sold=book.sell.take(trigger+DELAY,1440,buys.got,SHARE)
    left=sold.used<buys.got*(1-1e-12)
    paid=np.minimum(CAP,buys.used*BUY)
    return paid,sold.got*SELL-paid,trigger,left


def verify(day,asset,book,j,values):
    t=int(CLOCK[j])
    tx=audit.checked(book,CAP,RULE,"hour",(day,t,asset),{},None)
    paid,net,trigger,left=[v[j] for v in values]
    m.check((tx is not None)==(paid>0),"Miss disagrees")
    e.match(float(net),tx.net if tx else 0.)
    e.match(float(paid),tx.paid if tx else 0.)
    if tx:
        m.check(tx.trigger==trigger and bool(tx.left)==left,"Exit mismatch")


def run():
    code=version()
    m.check(len(DAYS)==539 and DELAY==1 and len(CLOCK)==264 and d.a.verified(),"Unexpected panel")
    files=tape.manifest()
    ROOT.mkdir(exist_ok=True,parents=True)
    arrays=[np.empty(SHAPE,dtype=dt) for dt in (float,float,np.int16,bool)]
    checks=0
    for i,day in enumerate(DAYS):
        for k,asset in enumerate(m.ASSETS):
            market=tape.read(day,asset,files)
            values=label(market)
            for j in (0,(i*8+k)%len(CLOCK),len(CLOCK)-1):
                verify(day,asset,market,j,values)
                checks+=1
            for field,value in zip(arrays,values,strict=True):
                field[i,:,k]=value
        if i%50==0:
            print(i,day,flush=True)
    m.check(version()==code and files==tape.manifest(),"Sources changed")
    path=ROOT/"labels.npz"
    np.savez(path,days=DAYS,clock=CLOCK,assets=m.ASSETS,paid=arrays[0],net=arrays[1],trigger=arrays[2],left=arrays[3])
    info=dict(code=code,sha=m.digest(path),rows=arrays[0].size,checks=checks,
              misses=int((arrays[0]==0).sum()),residual=int(arrays[-1].sum()))
    m.atomic(ROOT/"labels.json",json.dumps(info,indent=2))
    print(info["rows"],info["misses"],info["residual"])


if __name__=="__main__":
    m.lower_priority()
    run()
