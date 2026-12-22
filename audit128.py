"""Independent cumulative fills and risk checks for all three account scenarios."""
import csv
import json
import numpy as np
import score128 as s
from score128 import x,m,r,z,ROOT,SCENARIOS,ARMS,check,WINDOWS


def verify(book,at,rule,spec,tx,orders):
    share,slip,buy,sell=rule.rates()
    start=at+5+rule.delay//60
    m.check(rule.delay%60==0,"Audit requires full-minute entry")
    fill=book.buy.take(start,start+1,spec.cap/buy,share)
    if not fill.used:
        m.check(tx is None and not orders,"Phantom purchase")
        return
    spent,qty=float(fill.used),float(fill.got)
    price=spent/qty
    lag=rule.exit_delay//60
    end=at+60
    schedule={}
    for drop in spec.drops:
        t=next((i+1 for i in range(start,end) if book.close[i]<=price*(1-drop)),end)
        schedule[t]=schedule.get(t,0)+1
    m.check(sorted(schedule)==[order[0] for order in orders],"Bad exit trigger")
    sold=cash=0.
    count=0
    last=0
    marks=book.close[start:]*qty*sell-spent*buy
    for j,t in enumerate(sorted(schedule)):
        count+=schedule[t]
        due=qty*count/len(spec.drops) if count<len(spec.drops) else qty
        begin=t+lag
        stop=sorted(schedule)[j+1]+lag if j+1<len(schedule) else 1440
        order=orders[j]
        m.check(order[:4]==(t,count,begin,stop),"Overlapping windows")
        out=book.sell.take(begin,stop,due-sold,share)
        check.match(order[4],float(out.used))
        check.match(order[5],float(out.got))
        if out.used:
            last=int(out.last_us)//z.UNIT
        part=book.sell.take(begin,np.arange(begin+1,stop+1),due-sold,share)
        marks[begin-start:stop-start]=(cash+part.got+(qty-sold-part.used)*book.close[begin:stop])*sell-spent*buy
        sold+=float(out.used)
        cash+=float(out.got)
    if sold<qty*(1.-1e-12):
        last=1439
    m.check(last==tx.last and min(schedule)==tx.trigger,"Exit mismatch")
    check.match(spent*buy,tx.paid)
    check.match(qty,tx.qty)
    check.match(cash*sell-spent*buy,tx.net)
    marks[last-start]=tx.net
    np.testing.assert_allclose(marks[:last-start+1],tx.marks,atol=1e-7,rtol=0.)


def run():
    report=r.ready94.load(ROOT/"result.json")
    m.check(report["code"]==s.version() and
        all(m.digest(ROOT/k)==h for k,h in report["files"].items()),"Wrong results")
    with (ROOT/"trades.csv").open(newline="") as src:
        ledger={(v["scenario"],v["arm"],v["day"],v["asset"]):v for v in csv.DictReader(src)}
    cache={(sc,arm):{} for sc in SCENARIOS for arm in ARMS}
    n=parts=0
    for day,asset,book,at,tick,vol in s.selection():
        for arm in ARMS:
            spec=x.policy(arm,vol)
            for sc,rule in SCENARIOS.items():
                tx,orders=x.execute(book,at,tick,rule,spec)
                verify(book,at,rule,spec,tx,orders)
                record=ledger.pop((sc,arm,day,asset))
                check.match(float(record["net"] or 0),tx.net if tx else 0.)
                cache[sc,arm].setdefault(day,[]).append((asset,at,tx))
                n+=1
                parts+=len(orders)
    m.check(not ledger,"Extra trades")
    count=0
    for window,days in WINDOWS.items():
        for (sc,arm),events in cache.items():
            ref=report["periods"][window]["scenarios"][sc]["arms"][arm]
            for sample,skip in (("all",()),("ex3",ref["removed"])):
                stats,_,trades=x.account(days,events,skip)
                s.s.same(stats,ref[sample])
                m.check(stats["partial"]==sum(tx.cap-tx.paid>1e-8 for _,_,tx in trades),"Partial drift")
                count+=1
    info=dict(orders=n,exits=parts,accounts=count,code=m.digest(m.BASE/"audit128.py"),
              source=m.digest(ROOT/"result.json"))
    m.atomic(ROOT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    m.lower_priority()
    run()
