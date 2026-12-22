"""Evaluate absolute and historical-relative probabilities against net fills and matched controls."""
import json
import numpy as np
import rank117 as r
from rank117 import s,u,d,a,m,o,ROOT,CALENDAR,K,ARMS


def inputs():
    meta=a.ready94.load(ROOT/"thresholds.json")
    path=ROOT/"limits.npz"
    m.check(meta["code"]==r.version() and meta["sha"]==m.digest(path),"Wrong boundary source")
    with np.load(path,allow_pickle=False) as z:
        limits=z["limits"]
        m.check(tuple(z["days"])==CALENDAR and limits.shape==(len(CALENDAR),2),"Wrong axes")
    x,y=s.read()
    net=u.w.labels()[u.START:]
    m.check(net.shape==x.shape[:3],"Mismatched clock")
    return x,y,net,limits


def contrast(net,price,p,i,j,k):
    total=len(i)
    if not total:
        return dict(n=0,days=0)
    idx=i,j,k
    chosen=net[idx]
    other=(net[i,j].sum(1)-chosen)/(d.W-1)
    same=net.mean(1)[i,k]
    count=np.bincount(i,minlength=len(net))
    valid=count>0
    def equal_day(x):
        return float((np.bincount(i,weights=x,minlength=len(net))[valid]/count[valid]).mean())
    def conditional(mask):
        return float(chosen[mask].mean()) if mask.any() else None
    return dict(n=total,days=int(valid.sum()),peak=int(count.max()),p=float(p[idx].mean()),
                cleared=float((price[idx]>u.BARRIER).mean()),win=float((chosen>0).mean()),
                payoff=conditional(chosen>0),loss=conditional(chosen<0),
                net=float(chosen.mean()),same_asset=float(same.mean()),peers=float(other.mean()),
                equal_days=equal_day(chosen),timing=equal_day(chosen-same),selection=equal_day(chosen-other))


def groups(p,limits):
    best=p.max(-1)
    lower=limits[:,0,None]
    upper=limits[:,1,None]
    m.check((lower<=upper).all(),"Unordered thresholds")
    return {"lower":best<=lower,"middle":(best>lower)&(best<=upper),"top":best>upper}


def diagnostics(p,limits,net,price):
    result={}
    for name,mask in groups(p,limits).items():
        i,j=np.nonzero(mask)
        k=p[i,j].argmax(1)
        result[name]=contrast(net,price,p,i,j,k)
    m.check(sum(v["n"] for v in result.values())==len(p)*K,"Incomplete ranks")
    return result


def replay(days,p,prior,cut,files,skip=None):
    accounts={(k,sc):s.sim.q.Account(k,sc,diagnostics=False,excluded=() if skip is None else skip[k,sc])
              for k in ARMS for sc in o.SCENARIOS}
    def pad(x):
        return np.pad(x,((0,o.N-K),(0,0)))
    for i,day in enumerate(days):
        cache={}
        def market(k):
            if k not in cache:
                cache[k]=s.sim.tape.read(day,m.ASSETS[k],files)
            return cache[k]
        prob,ref=pad(p[i]),pad(prior[i])
        for arm,raw in r.choose(p[i],np.full(K,cut[i])).items():
            score=pad(raw)
            for sc in o.SCENARIOS:
                acc=accounts[arm,sc]
                offset=len(acc.orders)
                filled=len(acc.ledger)
                acc.day(day,score,prob,ref,market,lambda k,t,state:s.sim.hold(t,state))
                fills={minute:tx for _,minute,_,_,tx in acc.ledger[filled:]}
                for _,minute,asset,_,value,_,cap,executed,_ in acc.orders[offset:]:
                    tx=fills.get(minute)
                    j=minute//o.f.STEP
                    k=m.ASSETS.index(asset)
                    m.check(executed==(tx is not None) and k==p[i,j].argmax() and
                            value==p[i,j,k] and (value>cut[i] if arm=="relative" else value>=.60),
                            "Signal mismatch")
                    s.verify(market(k),minute,cap,sc,tx)
    return accounts


def account_metrics(acc,days,p,price,net):
    if not acc.orders:
        return dict(n=0,days=0)
    i,j,k=np.array([(days.index(day),minute//o.f.STEP,m.ASSETS.index(asset))
                    for day,minute,asset,*_ in acc.orders]).T
    return contrast(net,price,p,i,j,k)


def evaluate(name,sl,x,y,net,limits,files,orders,daily):
    days=CALENDAR[sl]
    p=x[sl,...,3]
    price=y[sl,...,0]
    args=days,p,x[sl,...,5],limits[sl,1],files
    main=replay(*args)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
    alt=replay(*args,skip=skip)
    passed=True
    report={}
    for arm in ARMS:
        scenarios={}
        for sc in o.SCENARIOS:
            row=dict(omitted=skip[arm,sc])
            for sample,group in (("all",main),("ex3",alt)):
                acc=group[arm,sc]
                stats=acc.summary()
                stats["stops"]=sum(tx.reason=="risk" for *_,tx in acc.ledger)
                row[sample]=stats
                if arm==ARMS[0]:
                    passed=passed and stats["active_days"]>=30 and stats["net"]>0 and not (
                        stats["halt"] or stats["residual"])
                orders.extend((name,sc,arm,sample,*t) for t in acc.orders)
                daily.extend((name,sc,arm,sample,day,v) for day,v in acc.daily.items())
            scenarios[sc]=row
        acc=main[arm,"normal"]
        bounds=s.sim.perf.bootstrap(list(acc.daily.values()),np.zeros(len(days)))["vs_cash"]
        if arm==ARMS[0]:
            passed=passed and bounds["low"]>0
        report[arm]=dict(scenarios=scenarios,normal_bounds=bounds,
                         matched=account_metrics(acc,days,p,price,net[sl]))
    return dict(passed=bool(passed),arms=report),main


def run():
    x,y,net,limits=inputs()
    files=s.sim.tape.manifest()
    orders=[]
    daily=[]
    periods={}
    folds={}
    passed=True
    for name,sl in s.PERIODS.items():
        periods[name],main=evaluate(name,sl,x,y,net,limits,files,orders,daily)
        passed=passed and periods[name]["passed"]
        for _,_,test in u.folds():
            start=a.DAYS[test.start]
            if start not in CALENDAR[sl]:
                continue
            part=slice(test.start-u.START,test.stop-u.START)
            groups_report=diagnostics(x[part,...,3],limits[part],net[part],y[part,...,0])
            total={k:float(sum(main[k,"normal"].daily[day] for day in CALENDAR[part])) for k in ARMS}
            passed=passed and total[ARMS[0]]>0
            folds[start]=dict(groups=groups_report,net=total)
        print(name,{arm:periods[name]["arms"][arm]["normal_bounds"] for arm in ARMS},flush=True)
    m.check(len(folds)==5,"Missing test fold")
    m.save_csv(ROOT/"orders.csv","period scenario arm sample day minute asset score p_clear prior cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","period scenario arm sample day net",daily)
    report=dict(passed=bool(passed),periods=periods,folds=folds,
                files={f:m.digest(ROOT/f) for f in ("orders.csv","daily.csv","thresholds.json")},
                code={f:m.digest(m.BASE/f) for f in ("score117.py","account95.py","check108.py",
                    "performance95.py","simulate100.py","plan100.json","positions95.py","tape100.py")})
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
