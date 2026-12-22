"""Evaluate observable relative gaps against the original reference and actual USDC fills."""
import json
import math
import numpy as np
import discount162 as a
import fills141 as direct
import check108 as alt
from discount162 import m,tape,ROOT,BUY,SELL,SEC,VARIANTS

LATENCIES=(0,1,5,15,60)
LOAD=lambda path:json.loads(path.read_text())


def verified():
    info=LOAD(ROOT/"input.json")
    m.check(info["code"]==a.version() and list(info["days"])==list(a.DAYS),"Changed selection")
    known=tape.manifest()
    out={}
    for day,sha in info["days"].items():
        path=ROOT/(day+".json")
        m.check(m.digest(path)==sha,"Damaged summary")
        row=LOAD(path)
        m.check(row["day"]==day and row["code"]==info["code"],"Inconsistent date")
        for k,r in row["checks"].items():
            src=m.target(day,0,k,"agg",quote="USDT")
            m.check(m.digest(src)==r["sha"] and row["sources"][k]==known[tape.path(day,k).name],"Source changed")
        out[day]=row
    return out


def take(side,begin,end,cap):
    used,got,times,_=direct.take(side,begin*SEC,end*SEC,cap,.01)
    total,value,ticks,_=alt.take(side,begin*SEC,end*SEC,cap,.01)
    np.testing.assert_allclose([used,got],[total,value],rtol=1e-10,atol=1e-8)
    m.check(bool(times)==bool(ticks) and (not times or begin*SEC<=times[0]<=times[-1]<end*SEC),"Order clock")
    return used,got


def order(book,at,fair,delay):
    m.check(delay in LATENCIES and 10<=at<=a.STOP and fair>0,"Invalid clock")
    spent,qty=take(book.buy,at+delay,at+delay+5,500/BUY)
    if not spent:
        return dict(filled=False,net=0.,paid=0.,residual=False,survived=False)
    sold,got=take(book.sell,at+900+delay,86400,qty)
    paid=spent*BUY
    m.check(0<paid<=500+1e-8,"Budget exceeded")
    return dict(filled=True,net=got*SELL-paid,paid=paid,residual=bool(sold<qty*(1-1e-12)),
                survived=bool(qty*fair*SELL>paid),price=spent/qty,edge_bp=10000*(qty*fair*SELL/paid-1))


def summarize(samples):
    y=[r["net"] for r in samples]
    return dict(signals=len(samples),fills=sum(v["filled"] for v in samples),
                full=sum(v["paid"]>=500-1e-8 for v in samples),paid=math.fsum(v["paid"] for v in samples),
                covered=sum(v["survived"] for v in samples),residual=sum(v["residual"] for v in samples),
                winners=sum(v>0 for v in y),net=math.fsum(y),ex3=math.fsum(sorted(y,reverse=True)[3:]))


def run():
    rows=verified()
    results={}
    orders=[]
    errors=[]
    for arm in VARIANTS:
        sample=[r["summary"][arm] for r in rows.values()]
        total={k:sum(r[k] for r in sample) for k in ("valid","ten","hits","clocks")}
        total.update(maximum=max(r["maximum"] for r in sample if r["maximum"] is not None),
                     days=sum(bool(r["event"]) for r in sample))
        costs={d:[] for d in LATENCIES}
        for day,row in rows.items():
            event=row["summary"][arm]["event"]
            if not event:
                continue
            at,k=event["at"],event["asset"]
            book=tape.read(tape.path(day,k),day,k,row["sources"][k])
            m.check(event["gap"]>a.THRESHOLD and event["fair"]>event["usdc"]*BUY/SELL,"Gap mismatch")
            for d,values in costs.items():
                tx=order(book,at,event["fair"],d)
                orders.append(dict(day=day,arm=arm,delay=d,**event,**tx))
                values.append(tx)
        performance={d:summarize(z) for d,z in costs.items()}
        for delay in (5,15,60):
            res=performance[delay]
            if res["fills"]<30 or res["residual"] or res["net"]<=0 or res["ex3"]<=0:
                errors.append(arm+"/"+str(delay))
        results[arm]=dict(total=total,performance=performance)
        print(arm,total,performance[5])
    evidence=dict(usdt_groups=sum(v["n"] for r in rows.values() for v in r["checks"].values()),
                  usdc_prints=sum(v[2] for r in rows.values() for v in r["sources"].values()))
    info=dict(code={k:m.digest(m.BASE/k) for k in ("score162.py","fills141.py","check108.py","reports/discount162/input.json")},
              evidence=evidence,results=results,orders=orders,errors=errors)
    m.atomic(ROOT/"result.json",json.dumps(info,indent=2,allow_nan=False))
    print(evidence,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
