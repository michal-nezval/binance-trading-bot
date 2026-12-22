"""Separate causal portfolio replay and fixed-entry matched selection diagnostics."""
import csv
import json
import numpy as np
import entry125 as e
import replay123 as ref
import score119 as base
from entry125 import CLOCK,ROOT,K,o,m,u,a,bootstrap
from replay123 import PRIMARY,COHORTS,q,STEP

ARMS=("original","model","volatility")


def version():
    return dict(e.version(),**{k:m.digest(m.BASE/k) for k in ("score125.py","reports/entry125/fit.json",
        "score119.py","score116.py","account95.py","check108.py","simulate100.py","replay123.py",
        "reports/alerts124/trades.csv","reports/alerts124/result.json","reports/alerts124/audit.json")})


def random_selection(months,keep,net):
    months,keep,net=np.asarray(months),np.asarray(keep,bool),np.asarray(net,float)
    m.check(keep.shape==net.shape==months.shape and net.ndim==1,"Unmatched subset")
    rng=np.random.default_rng(125)
    trials=np.zeros(10000)
    expected=0.
    varying=0
    for month in np.unique(months):
        part=months==month
        x=net[part]
        n=int(keep[part].sum())
        expected+=n*x.mean()
        if n==0:
            continue
        if n==len(x):
            trials+=x.sum()
        else:
            varying+=1
            draws=rng.random((len(trials),len(x)))
            ids=np.argpartition(draws,n-1,axis=1)[:,:n]
            trials+=x[ids].sum(1)
    actual=float(net[keep].sum())
    return dict(expected=float(expected),gain=float(actual-expected),variable_months=varying,
                random95=np.quantile(trials,[.025,.975]).tolist(),
                tail=float((1+(trials>=actual-1e-9).sum())/(1+len(trials))) if np.ptp(trials)>1e-9 else None)


def fixed(records,allowed):
    days,slots,assets,net,fill,stop=map(np.asarray,zip(*records,strict=True))
    idx=days,slots,assets
    month=np.asarray([CLOCK[j][:7] for j in days])
    result={}
    for arm,values in allowed.items():
        keep=values[idx]
        stats=dict(sent=int(keep.sum()),filled=int((fill&keep).sum()),stop=int((stop&keep).sum()),
                   winners=int(((net>0)&keep).sum()),net=float(net[keep].sum()),
                   skipped_profit=float(net[(~keep)&(net>0)].sum()),avoided_loss=-float(net[(~keep)&(net<0)].sum()))
        if arm!="original":
            stats["matched"]=random_selection(month,keep,net)
        result[arm]=stats
    return result


def records():
    root=ROOT.parent/"alerts124"
    info=a.ready94.load(root/"result.json")
    m.check(info["sha"]==m.digest(root/"trades.csv") and
        a.ready94.load(root/"audit.json")["source"]==m.digest(root/"result.json"),"Changed fixed orders")
    data={(k,sc):[] for k in COHORTS for sc in o.SCENARIOS}
    with (root/"trades.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            data[row["cohort"],row["scenario"]].append((CLOCK.index(row["day"]),int(row["minute"])//STEP,
                m.ASSETS.index(row["asset"]),float(row["original"]),row["filled"]=="True",row["stop"]=="True"))
    return data


def broad(p):
    net=u.w.labels()[u.START:]
    y=e.src.read()[u.START:]
    return [(di,j,k,net[di,j,k],y[di,j,k]>=0,y[di,j,k]>0) for di in range(len(CLOCK))
            for j in (0,60,120,180) for k in [int(p[di,j].argmax())]]


def select(p,keep):
    # Reject the entire clock if the original leader fails. Never promote the runner-up.
    leader=p.argmax(-1)
    accept=base.breadth(p)&np.take_along_axis(keep,leader[...,None],axis=-1)[...,0]
    return np.where(accept[...,None],p,0.)


def replay(p,prior,allowed,files,skip=None):
    account={(arm,sc):q.Account(arm,sc,diagnostics=False,excluded=() if skip is None else skip[arm,sc])
             for arm in ARMS for sc in o.SCENARIOS}
    def pad(z):
        return np.pad(z,((0,o.N-K),(0,0)))
    for i,day in enumerate(CLOCK):
        cache={}
        def market(k):
            if k not in cache:
                cache[k]=ref.ref.sim.tape.read(day,m.ASSETS[k],files)
            return cache[k]
        prob,reference=pad(p[i]),pad(prior[i])
        for arm in ARMS:
            score=pad(select(p[i],allowed[arm][i]))
            for sc in o.SCENARIOS:
                acc=account[arm,sc]
                offset=len(acc.orders)
                before=len(acc.ledger)
                acc.day(day,score,prob,reference,market,lambda k,t,state:ref.ref.sim.hold(t,state))
                fills={at:tx for _,at,_,_,tx in acc.ledger[before:]}
                for _,at,asset,value,_,_,cap,executed,net in acc.orders[offset:]:
                    j=at//STEP
                    k=m.ASSETS.index(asset)
                    tx=fills.get(at)
                    m.check((tx is not None)==executed and value>=.60 and
                            (p[i,j]>=.60).sum()>=4 and p[i,j].argmax()==k and allowed[arm][i,j,k],
                            "Substitution or unmatched order")
                    ref.ref.verify(market(k),at,cap,sc,tx)
    return account


def run():
    code=version()
    out,fit=e.read()
    paths,prior,_=base.inputs()
    p=paths["consensus"]
    allowed=e.allow(out)
    frozen=records()
    pairs={k:{sc:fixed(frozen[k,sc],allowed) for sc in o.SCENARIOS} for k in COHORTS}
    general=fixed(broad(p),allowed)
    files=ref.ref.sim.tape.manifest()
    main=replay(p,prior,allowed,files)
    skip={k:tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3]) for k,acc in main.items()}
    alt=replay(p,prior,allowed,files,skip)
    orders=[]
    daily=[]
    results={}
    matched=pairs[PRIMARY]["normal"]["model"]["matched"]
    passed=bool(fit["full"]["improvement"]["atr"]["low"]>0 and matched["tail"] is not None and
                matched["tail"]<.05 and matched["gain"]>0)
    for sc in o.SCENARIOS:
        acc=main["original",sc]
        m.check([(CLOCK.index(day),at//STEP,m.ASSETS.index(asset),net,fill) for
                day,at,asset,_,_,_,_,fill,net in acc.orders]==[row[:5] for row in frozen[PRIMARY,sc]],
                "Changed baseline")
        pnl={k:list(main[k,sc].daily.values()) for k in ARMS}
        bounds=bootstrap(pnl["model"],pnl["original"])
        bounds["vs_original"]=bounds.pop("vs_price")
        bounds["vs_volatility"]=bootstrap(pnl["model"],pnl["volatility"])["vs_price"]
        if sc=="normal":
            passed=passed and all(r["low"]>0 for r in bounds.values())
        arms={}
        for arm in ARMS:
            records_arm=dict(omitted=skip[arm,sc])
            for name,group in (("all",main),("ex3",alt)):
                account=group[arm,sc]
                info=account.summary()
                info["stops"]=sum(tx.reason=="risk" for *_,tx in account.ledger)
                if arm=="model":
                    passed=passed and info["net"]>0 and info["active_days"]>=30 and not (info["halt"] or info["residual"])
                records_arm[name]=info
                for tx in account.orders:
                    day,at,asset=tx[:3]
                    orders.append((sc,arm,name,*tx,*out[CLOCK.index(day),at//STEP,m.ASSETS.index(asset)]))
                daily.extend((sc,arm,name,day,v) for day,v in account.daily.items())
            arms[arm]=records_arm
        results[sc]=dict(arms=arms,bounds=bounds)
        print(sc,[(k,len(main[k,sc].ledger),round(sum(v),2)) for k,v in pnl.items()],flush=True)
    m.check(code==version(),"Changed evidence")
    m.save_csv(ROOT/"orders.csv","scenario arm sample day minute asset score probability prior cap filled net risk atr_risk atr median risk_prior",orders)
    m.save_csv(ROOT/"daily.csv","scenario arm sample day net",daily)
    report=dict(code=code,files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")},
                fixed=pairs,general=general,accounts=results,passed=bool(passed))
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
