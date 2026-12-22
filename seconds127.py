"""One-minute acquisition after a known trade time, with risk checks on partial inventory."""
from dataclasses import dataclass
import numpy as np
import rest126 as r
from rest126 import m,o,tape,ready94,check,STEP,UNIT,TICKET,STOP,WINDOWS

ROOT=m.BASE/"reports/seconds127"
SEC=UNIT//60
FEE=o.f.PLAN["fee"]


@dataclass(frozen=True)
class Timing:
    clock:str
    delay:int
    exit_delay:int
    thin:bool=False

    def rates(self):
        _,share,slip=o.f.PLAN["scenarios"]["thin" if self.thin else "normal"]
        return share,slip,(1+slip)*(1+FEE),(1-slip)*(1-FEE)


ARMS={f"{kind}_{buy}_{sell}":Timing(kind,buy,sell) for kind in ("tick","grid")
      for buy,sell in ((15,60),(60,60),(15,15),(60,15),(180,180),(180,60),(60,180))}
ARMS["thin"]=Timing("tick",15,60,True)
PRIMARY="tick_15_60"
REQUIRED=(PRIMARY,"thin","tick_60_60","tick_180_180")


def version():
    return dict(r.src.version(),**{k:m.digest(m.BASE/k) for k in ("plan127.json","seconds127.py",
        "rest126.py","score126.py","audit126.py","check108.py","reports/through126/events.json",
        "reports/through126/audit.json","reports/through126/result.json")})


def evidence():
    import score126
    report=ready94.load(r.ROOT/"result.json")
    audit=ready94.load(r.ROOT/"audit.json")
    events=ready94.load(r.ROOT/"events.json")
    m.check(report["code"]==score126.version() and events["code"]==r.src.version()
            and audit["source"]==m.digest(r.ROOT/"result.json") and
            audit["code"]==m.digest(m.BASE/"audit126.py") and
            all(m.digest(r.ROOT/k)==v for k,v in report["files"].items()),"Reference mismatch")
    return events["results"],report,audit


def start(at,tick,rule):
    grid=(at+STEP)*UNIT
    m.check(rule.clock in ("tick","grid") and (at+1)*UNIT<=tick<grid and
            rule.delay>0 and rule.exit_delay>0,"Invalid decision")
    return (tick if rule.clock=="tick" else grid)+rule.delay*SEC


def execute(book,at,tick,rule):
    share,slip,buy,sell=rule.rates()
    begin=start(at,tick,rule)
    cutoff=begin+UNIT
    trigger=at+60
    spent=qty=0.
    reason="time"
    acquired={}
    fills=[]
    first=None
    for j in range(begin//UNIT,trigger):
        if j*UNIT<cutoff and spent<TICKET/buy:
            value,units,times,_=check.take(book.buy,max(begin,j*UNIT),min(cutoff,(j+1)*UNIT),
                                           TICKET/buy-spent,share)
            if times:
                if first is None:
                    first=j
                fills.extend(times)
                spent+=value
                qty+=units
                acquired[j]=(spent,qty)
        if qty and book.close[j]<=spent/qty*(1-STOP):
            trigger=j+1
            reason="risk"
            break
        if not qty and (j+1)*UNIT>=cutoff:
            return None
    m.check(qty>0 and tick<begin<=fills[0]<=fills[-1]<min(trigger*UNIT,cutoff),"Future entry")
    sale=trigger*UNIT+rule.exit_delay*SEC
    sold,got,times,partial=check.take(book.sell,sale,1440*UNIT,qty,share)
    left=qty-sold if sold<(1.-1e-12)*qty else 0.
    last=1439 if left else times[-1]//UNIT
    paid=spent*buy
    gross=got-spent
    fee=FEE*((1+slip)*spent+(1-slip)*got)
    cost=slip*(spent+got)
    net=got*sell-paid
    marks=np.empty(last-first+1)
    used=received=amount=inventory=0.
    for j in range(first,last+1):
        amount,inventory=acquired.get(j,(amount,inventory))
        used,received=partial.get(j,(used,received))
        marks[j-first]=(received+(inventory-used)*book.close[j])*sell-amount*buy
    marks[-1]=net
    m.check(0<paid<=TICKET+1e-8 and first<trigger and trigger*UNIT<sale<=last*UNIT+UNIT-1
            and abs(gross-fee-cost-net)<1e-8,"Bad execution")
    tx=r.Trade(at,spent/qty,first,paid,qty,trigger,reason,sale//UNIT,last,left,gross,fee,cost,net,marks)
    return tx,(fills[0],fills[-1],sale,times[0] if times else -1,times[-1] if times else -1)


def selected():
    records,_,_=evidence()
    files=tape.manifest()
    for row in records:
        day,asset=row["day"],row["asset"]
        book=tape.read(day,asset,files)
        event=r.choose(row["events"],book.close,"normal")
        if event is not None:
            yield day,asset,book,int(event[0]),int(event[4])


def replay():
    events={k:{} for k in ARMS}
    rows=[]
    for day,asset,book,at,tick in selected():
        for key,rule in ARMS.items():
            output=execute(book,at,tick,rule)
            tx=output[0] if output else None
            events[key].setdefault(day,[]).append((asset,at,tx))
            detail=(*output[1],tx.paid,tx.qty,tx.price,tx.trigger,tx.reason,tx.net,tx.left) if tx else (None,)*12
            rows.append((key,day,asset,at,tick,start(at,tick,rule),*detail))
    return events,rows
