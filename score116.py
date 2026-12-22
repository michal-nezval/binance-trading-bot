"""Evaluate forecasts and independently reprice every order of three account policies."""
import json
import numpy as np
import separate116 as u
import check108
import simulate100 as sim
from separate116 import m,a,o,d,K,EARLY,DAYS,CALENDAR,ROOT,BUY,SELL

ARMS=("weighted","product","price")
PERIODS={"early":slice(0,len(EARLY)),"recent":slice(len(EARLY),len(CALENDAR))}
TICKET=o.f.TICKET


def read():
    info=a.ready94.load(ROOT/"fit.json")
    m.check(info["ready"]==a.verified() and info["code"]==u.version(),"Changed model inputs")
    values=[]
    for name,key,file in (("signals","out","forecasts"),("labels","y","outcomes")):
        path=ROOT/(file+".npz")
        m.check(info[name]==m.digest(path),"Wrong file")
        with np.load(path,allow_pickle=False) as z:
            m.check(tuple(z["days"])==CALENDAR and tuple(z["assets"])==m.ASSETS
                    and (name!="signals" or tuple(z["fields"])==u.FIELDS),"Wrong clock")
            values.append(z[key])
    return values


def rank(x):
    plain,weighted,frac=x[...,0],x[...,1],x[...,2]
    m.check(((frac>=0)&(frac<=1)).all() and np.isfinite(x).all(),"Invalid score input")
    def net(gross):
        return TICKET*((1+gross)*SELL/BUY-1)
    return dict(weighted=frac*net(weighted),product=frac*net(plain),price=net(plain))


def quality(x,y):
    price,fraction,printed=y[...,0],y[...,1],y[...,2]
    scores=rank(x)
    result=dict(n=price.size,both_printed=int(printed.sum()),paid=float(TICKET*fraction.mean()))
    actual=price>u.BARRIER
    for name,err,base in (("paid_mae",TICKET*np.abs(x[...,2]-fraction),TICKET*np.abs(x[...,4]-fraction)),
                           ("brier",(x[...,3]-actual)**2,(x[...,5]-actual)**2)):
        gain=(base-err).mean((1,2))
        ci=sim.perf.bootstrap(gain/len(gain),np.zeros_like(gain))["vs_cash"]
        result[name]=dict(model=float(err.mean()),historical=float(base.mean()),improvement=ci)
    result["positive_leaders"]={}
    for arm,ev in scores.items():
        i,j=np.nonzero(ev.max(-1)>0)
        k=ev[i,j].argmax(-1)
        idx=i,j,k
        stats=dict(rows=len(i),days=len(np.unique(i)))
        if len(i):
            stats.update(predicted_ev=float(ev[idx].mean()),predicted_paid=float(TICKET*x[...,2][idx].mean()),
                         actual_paid=float(TICKET*fraction[idx].mean()),gross_bp=float(price[idx].mean()*10000),
                         probability=float(x[...,3][idx].mean()),cleared=float(actual[idx].mean()))
        result["positive_leaders"][arm]=stats
    return result


def verify(book,minute,cap,scenario,tx):
    delay,share,buy,sell=o.f.rates(scenario)
    unit=o.f.MINUTE
    first=minute+delay
    spent,qty,_,_=check108.take(book.buy,first*unit,(first+1)*unit,cap/buy,share)
    if not qty:
        m.check(tx is None,"Filled without prints")
        return
    m.check(tx is not None,"Lost purchase")
    trigger=minute+u.w.SPEC["hold"]
    for t in range(first,trigger):
        if book.close[t]<=spent/qty*(1-o.f.PLAN["stop"]):
            trigger=t+1
            break
    sold,cash,times,_=check108.take(book.sell,(trigger+delay)*unit,1440*unit,qty,share)
    last=1439 if qty-sold>qty*1e-12 else times[-1]//unit
    m.check((first,trigger,trigger+delay,last)==(tx.first,tx.trigger,tx.sale,tx.last),"Wrong execution clock")
    for l,r in ((qty,tx.qty),(spent*buy,tx.paid),(cash*sell-spent*buy,tx.net),(cash-spent,tx.gross)):
        check108.match(l,r)


def replay(x,days,files,omit=None):
    def pad(z):
        return np.pad(z,((0,o.N-K),(0,0)))
    accounts={(k,sc):sim.q.Account(k,sc,diagnostics=False,excluded=() if omit is None else omit[k,sc])
              for k in ARMS for sc in o.SCENARIOS}
    for i,day in enumerate(days):
        cache={}
        def market(k):
            if k not in cache:
                cache[k]=sim.tape.read(day,m.ASSETS[k],files)
            return cache[k]
        p,b=pad(x[i,...,3]),pad(x[i,...,5])
        for k,ev in rank(x[i]).items():
            score=pad(ev)
            for sc in o.SCENARIOS:
                acc=accounts[k,sc]
                offset=len(acc.orders)
                first=len(acc.ledger)
                acc.day(day,score,p,b,market,lambda k,t,state:sim.hold(t,state))
                fills={minute:tx for _,minute,_,_,tx in acc.ledger[first:]}
                for _,minute,asset,expected,_,_,cap,filled,net in acc.orders[offset:]:
                    tx=fills.get(minute)
                    m.check(filled==(tx is not None) and expected>0,"Invalid decision")
                    verify(market(m.ASSETS.index(asset)),minute,cap,sc,tx)
    return accounts


def evaluate(x,y,days,files,period,orders,daily):
    quality_report=quality(x,y)
    main=replay(x,days,files)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
    alt=replay(x,days,files,skip)
    passed=True
    scenarios={}
    for sc in o.SCENARIOS:
        def returns(k):
            return list(main[k,sc].daily.values())
        bounds=sim.perf.bootstrap(returns(ARMS[0]),returns("price"))
        bounds["vs_product"]=sim.perf.bootstrap(returns(ARMS[0]),returns("product"))["vs_price"]
        arms={}
        for arm in ARMS:
            report=dict(omitted=skip[arm,sc])
            for name,group in (("all",main),("ex3",alt)):
                acc=group[arm,sc]
                stats=acc.summary()
                stats["stops"]=sum(tx.reason=="risk" for *_,tx in acc.ledger)
                stats["paid"]=sum(tx.paid for *_,tx in acc.ledger)
                stats["expected"]=sum(row[3] for row in acc.orders)
                report[name]=stats
                if arm==ARMS[0]:
                    passed=passed and stats["active_days"]>=30 and stats["net"]>0 and not (
                        stats["halt"] or stats["residual"])
                fills={(day,minute):tx for day,minute,_,_,tx in acc.ledger}
                for row in acc.orders:
                    day,minute,asset=row[:3]
                    idx=days.index(day),minute//o.f.STEP,m.ASSETS.index(asset)
                    tx=fills.get((day,minute))
                    paid=tx.paid if tx else 0.
                    if sc=="normal":
                        check108.match(paid,min(row[6],TICKET*y[idx][1]))
                    orders.append((period,sc,arm,name,*row,TICKET*x[idx][2],paid))
                daily.extend((period,sc,arm,name,day,v) for day,v in acc.daily.items())
            arms[arm]=report
        if sc=="normal":
            passed=passed and all(v["low"]>0 for v in bounds.values())
        scenarios[sc]=dict(bounds=bounds,arms=arms)
    return dict(passed=bool(passed),metrics=quality_report,scenarios=scenarios)


def run():
    x,y=read()
    files=sim.tape.manifest()
    m.check(sim.b.SPEC["hold"]==u.w.SPEC["hold"]==240,"Wrong holding time")
    orders=[]
    daily=[]
    results={}
    for name,sl in PERIODS.items():
        results[name]=evaluate(x[sl],y[sl],CALENDAR[sl],files,name,orders,daily)
        print(name,{k:z["all"]["net"] for k,z in results[name]["scenarios"]["normal"]["arms"].items()},flush=True)
    m.save_csv(ROOT/"orders.csv","period scenario arm sample day minute asset ev p_clear prior cap filled net predicted_paid paid",orders)
    m.save_csv(ROOT/"daily.csv","period scenario arm sample day net",daily)
    report=dict(passed=all(v["passed"] for v in results.values()),periods=results,
                files={f:m.digest(ROOT/f) for f in ("orders.csv","daily.csv","fit.json")},
                code={f:m.digest(m.BASE/f) for f in ("score116.py","account95.py","check108.py",
                    "performance95.py","simulate100.py","plan100.json","positions95.py","tape100.py")})
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
