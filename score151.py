"""Select at most one USDC position across the whole 5-minute grid."""
import json
import numpy as np
import expect151 as u
from expect151 import ROOT,m,LOAD,CAP,TEST,CLOCK,src,d
from labels151 import e,audit,tape

ARMS=("factored","direct")
COSTS=("normal","late","thin")


def version():
    return dict(u.version(),**{k:m.digest(m.BASE/k) for k in ("score151.py","reports/hour151/fit.json",
        "reports/paths134/fit.json","performance95.py","account95.py")})


def read():
    info=LOAD(ROOT/"fit.json")
    path=ROOT/"signals.npz"
    m.check(info["code"]==u.version() and info["sha"]==m.digest(path),"Changed model")
    with np.load(path,allow_pickle=False) as data:
        z=data["z"]
        m.check(tuple(data["days"])==TEST and tuple(data["assets"])==m.ASSETS
               and tuple(data["fields"])==u.FIELDS and np.array_equal(data["clock"],CLOCK)
               and z.shape==(len(TEST),len(CLOCK),8,len(u.FIELDS)) and np.isfinite(z).all(),"Bad axes")
    return z


def diagnostics(z):
    net,paid=u.labels()
    net=net[u.START:]
    paid=paid[u.START:]
    truth=net>0
    p,b=z[...,2],z[...,3]
    result=dict(n=net.size,wins=int(truth.sum()),misses=int((paid==0).sum()),
                mean=float(net.mean()),fill=float(paid.mean()/CAP),fill_pred=float(z[...,4].mean()),
                brier=float(np.mean((truth-p)**2)),base=float(np.mean((truth-b)**2)),
                calibration=d.a.reliability(p.ravel(),truth.ravel(),b.ravel(),
                    np.repeat(np.arange(len(TEST)),len(CLOCK)*8)))
    for i,arm in enumerate(ARMS):
        x=z[...,i]
        active=x>0
        result[arm]=dict(rmse=float(np.sqrt(np.mean((x-net)**2))),positives=int(active.sum()),
             forecast=float(x[active].mean()) if active.any() else None,
             realized=float(net[active].mean()) if active.any() else None,
             days=int(active.any((1,2)).sum()),clocks=int(active.any(2).sum()))
    return result


def day_replay(acc,day,z,market):
    acc.daily[day]=0.
    if acc.halt or day in acc.excluded:
        return
    start=acc.cash
    locked=-1
    scores=z[...,ARMS.index(acc.arm)]
    for i in np.flatnonzero(scores.max(1)>0):
        t=int(CLOCK[i])
        if t<=locked:
            continue
        k=int(np.argmax(scores[i]))
        ticket=min(CAP,acc.cash*.05)
        key=day,t,m.ASSETS[k]
        tx=audit.checked(market(k),ticket,e.RULES[acc.scenario],"hour",key,{},None)
        acc.orders.append((*key,float(scores[i,k]),float(z[i,k,2]),float(z[i,k,3]),ticket,
                           bool(tx),tx.net if tx else 0.))
        if not tx:
            continue
        m.check(t<tx.first<tx.trigger<=t+60 and tx.last>=tx.sale and tx.paid<=ticket,"Bad order")
        locked=tx.last
        marks=acc.cash+tx.marks
        peaks=np.maximum.accumulate(np.r_[acc.peak,marks])[1:]
        acc.drawdown=max(acc.drawdown,float((1-marks/peaks).max()))
        acc.peak=float(peaks[-1])
        acc.cash+=tx.net
        acc.ledger.append((*key,ticket,tx))
        if tx.left or acc.drawdown>=e.q.HALT:
            acc.halt=("inventory" if tx.left else "drawdown")+" "+day
            break
    acc.daily[day]=acc.cash-start


def replay(z,files,skip=None):
    results={(arm,sc):e.q.Account(arm,sc,diagnostics=False,excluded=() if not skip else skip[arm,sc])
             for arm in ARMS for sc in COSTS}
    for day,signals in zip(TEST,z,strict=True):
        cache={}
        def market(k):
            if k not in cache:
                cache[k]=tape.read(day,m.ASSETS[k],files)
            return cache[k]
        for acc in results.values():
            day_replay(acc,day,signals,market)
    return results


def describe(acc):
    stats=acc.summary()
    stats.update(omitted=acc.excluded,stops=sum(tx.reason=="risk" for *_,tx in acc.ledger),
                 paid=sum(tx.paid for *_,tx in acc.ledger),annualized=e.r.perf.annualized(stats["net"],len(TEST)))
    return stats


def reference():
    blocks,books,x,models=e.inputs()
    events={day:blocks["prints"][day] for day in TEST}
    def trade(day,t,budget,cost):
        market,key=books[day]
        return audit.checked(market,budget,e.RULES[cost],"learned",key,x,models)
    acc=e.z.replay(events,trade,500,"normal")
    e.capacity.verify(events,{("500","normal","standard"):acc})
    return describe(acc)


def issues(scores,groups,bounds):
    errors=[]
    if scores["brier"]>=scores["base"]:
        errors.append("probability")
    if groups["normal"]["factored"]["full"]["active_days"]<30:
        errors.append("sample")
    for sc,item in groups.items():
        for key,row in item["factored"].items():
            if row["net"]<=0 or row["halt"] or row["residual"]:
                errors.append(sc+"/"+key)
    for name,pair in bounds.items():
        if pair["low"]<=0:
            errors.append(name)
    return errors


def run():
    code=version()
    z=read()
    scores=diagnostics(z)
    print(scores["factored"],scores["direct"],scores["brier"],scores["base"],flush=True)
    files=tape.manifest()
    full=replay(z,files)
    skip={k:tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3]) for k,acc in full.items()}
    alt=replay(z,files,skip)
    groups={}
    rows=[]
    daily=[]
    for sc in COSTS:
        groups[sc]={}
        for arm in ARMS:
            records=groups[sc][arm]={}
            for kind,ledger in (("full",full),("ex3",alt)):
                acc=ledger[arm,sc]
                records[kind]=describe(acc)
                rows.extend((sc,arm,kind,*row) for row in acc.orders)
                daily.extend((sc,arm,kind,*row) for row in acc.daily.items())
                print(sc,arm,kind,len(acc.ledger),round(acc.cash-10000,2),acc.halt,flush=True)
    bounds=e.r.perf.bootstrap(*(list(full[k,"normal"].daily.values()) for k in ARMS))
    bounds["vs_direct"]=bounds.pop("vs_price")
    control=reference()
    m.check(code==version() and files==tape.manifest(),"Sources changed")
    m.save_csv(ROOT/"orders.csv","cost arm kind day minute asset score prob base budget filled net",rows)
    m.save_csv(ROOT/"daily.csv","cost arm kind day net",daily)
    errors=issues(scores,groups,bounds)
    result=dict(code=code,groups=groups,diagnostic=scores,reference=control,bounds=bounds,
        files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")},errors=errors,passed=not errors)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(bounds,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
