"""Capital and execution sensitivity of the 104 control, using uncropped day tapes."""
import math
import numpy as np
from execution108 import m,o,s,r,a,q,WINDOWS,Window,FEE,THIN,HIGH,MIN
from check108 import match,transaction

ROOT=m.BASE/"reports/size111"
PLAN=a.ready94.load(m.BASE/"plan111.json")
SIZES=tuple(PLAN["sizes"])
PRIMARY=PLAN["primary"]
RULES={sc:WINDOWS[sc] for sc in o.SCENARIOS}
RULES["combined_stress"]=Window(180,240,3,THIN,HIGH)


def price(book,at,budget,rule):
    """One full entry minute, then every eligible exit print through midnight."""
    m.check(20<=at<=1335 and at%5==0 and o.f.PLAN["minimum_submitted"]<=budget<=max(SIZES)
            and rule in RULES.values() and rule.start==rule.sale*60 and rule.end==rule.start+60,
            "Unsupported size or timing")
    buy=(1+FEE)*(1+rule.slip)
    sell=(1-FEE)*(1-rule.slip)
    first=at+rule.sale
    src=book.buy.take(first,first+1,budget/buy,rule.share)
    if not src.used:
        return None
    spent,qty=float(src.used),float(src.got)
    paid=min(budget,spent*buy)
    px=spent/qty
    stops=np.flatnonzero(book.close[first:at+60]<=px*(1-o.f.PLAN["stop"]))
    trigger=first+int(stops[0])+1 if len(stops) else at+60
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
    return q.Trade(first,trigger,sale,last,"risk" if len(stops) else "hour",paid,qty,px,left,got-spent,
                   fees,slip,net,int(src.first_us),int(src.last_us),int(dst.first_us),int(dst.last_us),marks,[])


def checked(book,at,cap,rule):
    tx=price(book,at,cap,rule)
    other=transaction(book,at,cap,rule)
    m.check(bool(tx)==bool(other),"Incorrect fill")
    if tx:
        fields,reason,marks=other
        m.check(tx.reason==reason,"Risk trigger mismatch")
        for field,value in fields.items():
            match(value,getattr(tx,field))
        np.testing.assert_allclose(tx.marks,marks,atol=1e-7,rtol=0.)
    return tx


def replay(events,fetch,size,scenario,excluded=()):
    m.check(size in SIZES and scenario in RULES,"Unsupported replay")
    acc=q.Account(str(size),scenario,excluded=excluded,diagnostics=False)
    for day,row in events.items():
        acc.daily[day]=0.
        ev=row["signal"]
        if not ev or acc.halt or day in excluded:
            continue
        cap=min(size,acc.cash*(size/q.INITIAL))
        minute,asset=ev["immediate"],ev["asset"]
        tx=fetch(day,minute,cap,scenario)
        acc.orders.append((day,minute,asset,1.,0.,0.,cap,tx is not None,0. if tx is None else tx.net))
        if not tx:
            continue
        m.check(tx.paid<=cap<=acc.cash,"Account overdrawn")
        equity=acc.cash+tx.marks
        peak=np.maximum.accumulate(np.r_[acc.peak,equity])[1:]
        acc.drawdown=max(acc.drawdown,float((1-equity/peak).max()))
        acc.peak=float(peak[-1])
        before=acc.cash
        acc.cash+=tx.net
        acc.daily[day]=acc.cash-before
        acc.ledger.append((day,minute,asset,cap,tx))
        if tx.left or acc.drawdown>=q.HALT:
            acc.halt=("inventory" if tx.left else "drawdown")+" "+day
    return acc


def runs(events,fetch):
    out={}
    for size in SIZES:
        for scenario in RULES:
            main=replay(events,fetch,size,scenario)
            out[str(size),scenario,"standard"]=main
            omit=tuple(sorted(main.daily,key=main.daily.get,reverse=True)[:3])
            out[str(size),scenario,"ex3"]=replay(events,fetch,size,scenario,omit)
            if r.OUTLIER in events:
                out[str(size),scenario,"without_oct10"]=replay(events,fetch,size,scenario,(r.OUTLIER,))
    return out


def describe(acc):
    stats=dict(**acc.summary(),omitted=list(acc.excluded),stops=sum(tx.reason=="risk" for *_,tx in acc.ledger),
               oct10=acc.daily.get(r.OUTLIER))
    total=math.fsum(order[6] for order in acc.orders)
    paid=math.fsum(t.paid for *_,t in acc.ledger)
    delays=[(t.sell_last-t.sale*MIN)/1e6 for *_,t in acc.ledger if not t.left]
    stats.update(requested=total,paid=paid,fill_pct=100*paid/total if total else None,
                 annualized_pct=r.perf.annualized(stats["net"],len(acc.daily)),
                 worst_day=min(acc.daily,key=acc.daily.get),worst_net=min(acc.daily.values()),
                 exit_over_minute=sum(t>=60 for t in delays),max_sale_seconds=max(delays,default=None),
                 p90_sale_seconds=float(np.quantile(delays,.9)) if delays else None)
    return stats


def summarize(ledgers,reference):
    result={}
    for sc in RULES:
        arms={}
        for size in SIZES:
            key=str(size)
            arms[key]={kind:describe(acc) for (k,name,kind),acc in ledgers.items() if k==key and name==sc}
            full=arms[key]["standard"]
            full["scaled_125"]=arms["125"]["standard"]["net"]*size/125
        if sc in o.SCENARIOS:
            for variant,ref in reference[sc]["arms"]["immediate"].items():
                m.check(all(arms["125"][variant][key]==value for key,value in ref.items()),
                        "Changed 104 result")
        bounds=r.perf.bootstrap(*(list(ledgers[str(size),sc,"standard"].daily.values())
                                  for size in (PRIMARY,125)))
        bounds["vs_125"]=bounds.pop("vs_price")
        result[sc]=dict(arms=arms,bounds=bounds)
    return result


def failures(groups):
    errors=[]
    for label,group in groups.items():
        for sc,res in group.items():
            primary=res["arms"][str(PRIMARY)]
            if sc=="normal" and res["bounds"]["vs_125"]["net"]<=0:
                errors.append(label+"/improvement")
            if label=="combined" and primary["standard"]["active_days"]<30:
                errors.append(sc+"/sample")
            for kind,stats in primary.items():
                if stats["halt"] or stats["residual"] or stats["net"]<=0:
                    errors.append("/".join([label,sc,kind]))
    for key,v in groups["combined"]["normal"]["bounds"].items():
        if v["low"]<=0:
            errors.append(key)
    return errors
