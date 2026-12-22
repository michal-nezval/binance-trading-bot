"""Evaluate size and conditional direction separately, then reprice actual orders."""
import json
import numpy as np
import audit100
import simulate100 as sim
import waves113 as w
from waves113 import a,d,m,o,ROOT,SPEC,K,LIMIT,ARMS

DAYS=d.tape.TEST


def signals():
    info=a.ready94.load(ROOT/"fit.json")
    path=ROOT/"signals.npz"
    m.check(info["code"]==w.version() and info["signals"]==m.digest(path),"Wrong fit")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==DAYS and tuple(z["assets"])==m.ASSETS
                and tuple(z["fields"])==w.FIELDS,"Axes changed")
        return {arm:z[arm] for arm in ARMS}


def gain_interval(gain,count):
    """Resample whole days in blocks, preserving the varying number of large outcomes."""
    span=sim.perf.SPAN
    n=len(count)
    rng=np.random.default_rng(9500)
    start=rng.integers(0,n,(sim.perf.REPEATS,(n+span-1)//span))
    idx=(start[:,:,None]+np.arange(span)).reshape(len(start),-1)[:,:n]%n
    draws=gain[idx].sum(1)/count[idx].sum(1)
    lo,hi=np.quantile(draws,[.025,.975])
    return dict(mean=float(gain.sum()/count.sum()),low=float(lo),high=float(hi))


def diagnostics(z,y):
    large=np.abs(y)>=LIMIT
    result={}
    for i,(name,mask,truth) in enumerate((("size",np.ones_like(large),large),
                                          ("direction",large,y>0))):
        count=mask.sum((1,2))
        losses={}
        row={}
        for arm,x in z.items():
            p=x[...,i]
            base=x[...,i+2]
            err=(p-truth)**2
            losses[arm]=(err*mask).sum((1,2))
            gain=(((base-truth)**2-err)*mask).sum((1,2))
            stats=a.reliability(p[mask],truth[mask],base[mask],np.nonzero(mask)[0])
            top=p[mask]>=np.quantile(p[mask],.9)
            stats.update(gain=gain_interval(gain,count),rate=float(truth[mask].mean()),
                         top_rate=float(truth[mask][top].mean()),top_count=int(top.sum()),
                         top_predicted=float(p[mask][top].mean()))
            row[arm]=stats
        row["context_gain"]=gain_interval(losses[ARMS[1]]-losses[ARMS[0]],count)
        result[name]=row
    return result


def instructions(x):
    """Only unconditional probabilities and EV are exposed to the account."""
    def pad(z):
        return np.pad(z,((0,o.N-K),(0,0)))
    return pad(x[...,4]),pad(x[...,0]*x[...,1]),pad(x[...,2]*x[...,3])


def replay(z,omit=None):
    files=d.tape.manifest()
    accounts={(k,s):sim.q.Account(k,s,excluded=() if omit is None else omit[k,s],diagnostics=False)
              for k in ARMS for s in o.SCENARIOS}
    for j,day in enumerate(DAYS):
        cache={}
        def market(k):
            if k not in cache:
                asset=m.ASSETS[k]
                path=d.tape.path(day,asset)
                cache[k]=d.tape.read(path,day,asset,files[path.name])
            return cache[k]
        for arm in ARMS:
            args=instructions(z[arm][j])
            for sc in o.SCENARIOS:
                acc=accounts[arm,sc]
                offset=len(acc.orders)
                acc.day(day,*args,market,lambda k,t,state:sim.hold(t,state))
                fills={minute:tx for date,minute,_,_,tx in acc.ledger if date==day}
                for _,minute,asset,ev,p,b,cap,filled,net in acc.orders[offset:]:
                    tx=fills.get(minute)
                    m.check((tx is not None)==filled and ev>0,"Invalid decision")
                    detail=dict(vars(tx),budget=cap) if filled else None
                    value,_=audit100.verify_trade(market(m.ASSETS.index(asset)),sc,minute,cap,detail)
                    audit100.match(value,net)
    return accounts


def attribution(z,y,account):
    """Compare forecasts with fixed-ticket outcomes at the actual decisions."""
    meta=a.ready94.load(ROOT/"fit.json")["folds"]
    keys=("large_loss","middle","large_win")
    total=np.zeros((3,4))
    for day,minute,asset,ev,_,_,_,_,_ in account.orders:
        idx=(DAYS.index(day),minute//o.f.STEP,m.ASSETS.index(asset))
        p,r=z[idx][:2]
        prob=np.array([p*(1-r),1-p,p*r])
        fold=max(d for d in meta if d<=day)
        amount=prob*meta[fold][account.arm]["means"]
        audit100.match(amount.sum(),ev)
        outcome=y[idx]
        actual=np.array(w.groups(outcome),float)
        total+=np.column_stack((prob,actual,amount,actual*outcome))
    return {k:dict(forecast_count=n,count=int(t),forecast_net=e,net=v)
            for k,(n,t,e,v) in zip(keys,total,strict=True)}


def run():
    m.check(sim.b.SPEC["hold"]==SPEC["hold"]==240,"Different sell clock")
    z=signals()
    y=w.labels()[d.START:]
    metrics=diagnostics(z,y)
    main=replay(z)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
    alt=replay(z,skip)
    passed=all(row[ARMS[0]]["gain"]["low"]>0 for row in metrics.values())
    scenarios={}
    orders=[]
    daily=[]
    for sc in o.SCENARIOS:
        intervals=sim.perf.bootstrap(*(list(main[k,sc].daily.values()) for k in ARMS))
        intervals["vs_intraday"]=intervals.pop("vs_price")
        arms={}
        for k in ARMS:
            r=dict(omitted=skip[k,sc])
            for name,acc in (("normal_days",main[k,sc]),("ex3",alt[k,sc])):
                summary=acc.summary()
                summary["stops"]=sum(t.reason=="risk" for *_,t in acc.ledger)
                r[name]=summary
                if k==ARMS[0]:
                    passed=passed and summary["active_days"]>=30 and summary["net"]>0 and not (
                        summary["halt"] or summary["residual"])
                orders.extend((sc,k,name,*row) for row in acc.orders)
                daily.extend((sc,k,name,day,v) for day,v in acc.daily.items())
            arms[k]=r
        if sc=="normal":
            passed=passed and all(v["low"]>0 for v in intervals.values())
        scenarios[sc]=dict(bounds=intervals,arms=arms)
    m.save_csv(ROOT/"orders.csv","scenario arm sample day minute asset ev p_large_win prior cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","scenario arm sample day net",daily)
    files={f:m.digest(ROOT/f) for f in ("orders.csv","daily.csv","fit.json")}
    code={f:m.digest(m.BASE/f) for f in ("score113.py","account95.py","simulate100.py","audit100.py",
                                       "audit99.py","performance95.py","plan100.json","positions95.py")}
    attribution_by_arm={k:attribution(z[k],y,main[k,"normal"]) for k in ARMS}
    result=dict(passed=bool(passed),metrics=metrics,scenarios=scenarios,files=files,code=code,
                reference_at_orders=attribution_by_arm)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    for k in ARMS:
        print(k,scenarios["normal"]["arms"][k]["normal_days"])


if __name__=="__main__":
    m.lower_priority()
    run()
