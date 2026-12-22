"""Replay the frozen repeat rule, its timing control and its selection control."""
import json
import numpy as np
import tape130 as f
import history130 as h
from history130 import ROOT, DAYS, WINDOWS, SCENARIOS, ARMS, m, s, o


def version():
    return dict(f.version(), **{k:m.digest(m.BASE/k) for k in ("score130.py","reports/confirm130/tapes.json")})


def schedule():
    events,_=s.read()
    for r in h.read():
        events[r["day"]].append(r)
    result={}
    for day,rows in events.items():
        repeats=list(h.repeat.repeated(rows))
        if day in h.OLD:
            m.check(repeats==[r for r in rows if int(r["repeat"])],"Changed repetition")
        result[day]=rows,repeats
    return result


def signals(rows,field):
    result=np.zeros((o.N,8))
    for r in rows:
        at=int(r["minute"])
        k=m.ASSETS.index(r[field])
        m.check(at%5==0 and at//5 in h.c.SLOTS and k>=2,"Invalid signal")
        result[at//5,k]=1.
    return result


def replay(events,early,files,skip=None):
    accounts={(w,sc,arm):s.q.Account(arm,sc,diagnostics=False,excluded=() if skip is None else skip[w,sc,arm])
              for w in WINDOWS for sc in SCENARIOS for arm in ARMS}
    pairs=[]
    blank=np.zeros((o.N,8))
    for i,day in enumerate(DAYS):
        rows,repeats=events.get(day,([],[]))
        books={}
        def market(k):
            if k not in books:
                asset=m.ASSETS[k]
                if day<h.a.DAYS[0]:
                    file=f.path(day,asset)
                    books[k]=f.tape.read(file,day,asset,early[file.name])
                else:
                    books[k]=s.sim.tape.read(day,asset,files)
            return books[k]
        if skip is None:
            for r in repeats:
                at=int(r["minute"])
                for field in ("lag","front"):
                    book=market(m.ASSETS.index(r[field]))
                    tx=s.q.order(book,at//5,o.f.TICKET,"normal",s.hold,False)
                    s.verify.verify(book,at,o.f.TICKET,"normal",tx,at+60)
                    pairs.append((day,at,field,r[field],tx is not None,tx.paid if tx else 0.,tx.net if tx else 0.))
        for arm in ARMS:
            score=signals(rows if arm=="original" else repeats,"front" if arm=="front" else "lag")
            for w in ("combined","older" if i<h.END else "development"):
                for sc in SCENARIOS:
                    acc=accounts[w,sc,arm]
                    n,b=len(acc.orders),len(acc.ledger)
                    acc.day(day,score,blank,blank,market,lambda k,t,state:s.hold(t,state))
                    fills={at:tx for _,at,_,_,tx in acc.ledger[b:]}
                    for _,at,asset,_,_,_,cap,filled,_ in acc.orders[n:]:
                        tx=fills.get(at)
                        m.check(filled==(tx is not None),"Order mismatch")
                        s.verify.verify(market(m.ASSETS.index(asset)),at,cap,sc,tx,at+60)
    return accounts,pairs


def matched(days,pairs):
    idx={day:i for i,day in enumerate(days)}
    values=np.zeros((2,len(days)))
    count=np.zeros(len(days),int)
    for day,at,field,asset,filled,paid,net in pairs:
        if day in idx:
            j=idx[day]
            values[int(field=="front"),j]+=net
            count[j]+=int(field=="lag")
    n=int(count.sum())
    m.check(n>0,"No matched entries")
    delta=values[0]-values[1]
    return dict(events=n,days=int((count>0).sum()),lag=float(values[0].sum()),front=float(values[1].sum()),
                per_event=s.bootstrap(delta/n,np.zeros(len(days)))["vs_cash"],
                mean_day=float((delta[count>0]/count[count>0]).mean()))


def eligible(record):
    return record["active_days"]>=30 and record["net"]>0 and not (record["halt"] or record["residual"])


def run():
    code=version()
    ref,extra=h.evidence()
    inputs=schedule(),f.manifest(),s.sim.tape.manifest()
    main,pairs=replay(*inputs)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
    alt,_=replay(*inputs,skip=skip)
    results={}
    orders=[]
    daily=[]
    for w,days in WINDOWS.items():
        scenarios={}
        passed=True
        for sc in SCENARIOS:
            pnl={}
            arms={}
            for arm in ARMS:
                key=w,sc,arm
                record=dict(omitted=skip[key])
                for tag,group in (("all",main),("ex3",alt)):
                    acc=group[key]
                    stats=acc.summary()
                    record[tag]=stats
                    if arm=="repeat":
                        passed=passed and eligible(stats)
                    if w=="development" and arm!="front":
                        prior=extra["results"]["all"][sc][tag] if arm=="repeat" else ref[
                            "periods"]["all"]["scenarios"][sc]["arms"]["lag"][tag]
                        m.check(stats=={k:v for k,v in prior.items() if k!="stops"},"129 mismatch")
                    if tag=="all":
                        pnl[arm]=list(acc.daily.values())
                    orders.extend((*key,tag,day,t,k,cap,filled,net) for day,t,k,_,_,_,cap,filled,net in acc.orders)
                    daily.extend((*key,tag,day,net) for day,net in acc.daily.items())
                arms[arm]=record
            bounds=s.bootstrap(pnl["repeat"],pnl["original"])
            bounds["vs_original"]=bounds.pop("vs_price")
            bounds["vs_front"]=s.bootstrap(pnl["repeat"],pnl["front"])["vs_price"]
            if sc=="normal":
                passed=passed and all(bounds[k]["low"]>0 for k in ("vs_cash","vs_original"))
            scenarios[sc]=dict(arms=arms,bounds=bounds)
            print(w,sc,[(k,round(v["all"]["net"],2),round(v["ex3"]["net"],2)) for k,v in arms.items()],flush=True)
        results[w]=dict(matched=matched(days,pairs),scenarios=scenarios,passed=passed,
                        selection=scenarios["normal"]["bounds"]["vs_front"]["low"]>0)
    m.save_csv(ROOT/"pairs.csv","day minute role asset filled paid net",pairs)
    m.save_csv(ROOT/"orders.csv","window scenario arm sample day minute asset cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","window scenario arm sample day net",daily)
    m.check(code==version(),"Changed evidence")
    out=dict(code=code,periods=results,passed=results["older"]["passed"],
             files={k:m.digest(ROOT/k) for k in ("pairs.csv","orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
