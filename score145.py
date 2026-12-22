"""Paired rotation and cross-basket transfer test. All entries use verified trade histories."""
from functools import lru_cache
import json
import numpy as np
from tape71 import tape
import fills141 as sim
import signals145 as g
from source145 import m,ROOT,DAYS,e,load

ARMS={f"{kind}_{name}":(kind,name) for kind in ("original","new","either") for name in ("learned","ten","hour")}


def version():
    return dict(g.version(),**{k:m.digest(m.BASE/k) for k in ("score145.py","reports/transfer145/signals.json",
        "reports/transfer145/archives.json","capacity111.py","performance95.py","account95.py")})


def prepare():
    events,x=g.read()
    assets=g.s.selection()
    src=load(ROOT/"archives.json")
    m.check(src["source"]==m.digest(ROOT/"signals.json") and
        [(r["asset"],r["day"]) for r in src["records"]]==g.jobs(events),"Unverified trade selection")
    originals,features=g.prior.read()
    x.update(features["fast"])
    models=load(g.p.ROOT/"fit.json")["models"]
    files=e.r.tape.manifest()
    books={}
    @lru_cache(2)
    def month(k,d):
        return g.s.bars(k,d)[1]
    total=0
    for ref in sorted(src["records"],key=lambda r:(r["asset"],r["day"])):
        k,d=ref["asset"],ref["day"]
        m.check(k in assets and g.s.fetch(k,d,"trades")[0]==ref,"Wrong daily file")
        raw=month(k,d[:7])[int(d[-2:])-1]
        data=tape(ref,raw)
        total+=len(data)
        books[d,k]=e.o.f.Market(data,raw[:,3])
    for d,entry in events.items():
        if "original" in entry:
            t,k=entry["original"]
            m.check((t,k)==originals[d]["fast"],"Original entry changed")
            books[d,k]=e.r.tape.read(d,k,files)
    @lru_cache(None)
    def fetch(d,t,k,cap,sc,name):
        return sim.checked(books[d,k],cap,e.RULES[sc],name,(d,t,k),x,models)
    return events,fetch,total


def calendar(events,kind):
    schedule={}
    for d in DAYS:
        g0=events.get(d,{})
        name=g.earliest(g0) if kind=="either" else kind
        sig=None
        if name in g0:
            t,k=g0[name]
            sig=dict(immediate=t,asset=k)
        schedule[d]=dict(signal=sig)
    return schedule


def accounts(events,kind,policy,scenario,fetch):
    signals=calendar(events,kind)
    def trade(d,t,cap,sc):
        return fetch(d,t,signals[d]["signal"]["asset"],cap,sc,policy)
    def play(skip=()):
        return e.z.replay(signals,trade,500,scenario,skip)
    full=play()
    omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
    runs=dict(standard=full,ex3=play(omit))
    checked=e.capacity.verify(signals,{("500",scenario,tag):acc for tag,acc in runs.items()})
    return runs,checked


def evaluate(groups):
    failures=[]
    for sc,g0 in groups.items():
        arms=g0["arms"]
        for tag in ("standard","ex3"):
            base,new,joint=(arms[k+"_learned"][tag] for k in ("original","new","either"))
            if new["net"]<=0 or joint["net"]<=base["net"] or any(
                    a["halt"] or a["residual"] for a in (new,joint)):
                failures.append(sc+"/"+tag)
        if sc=="normal":
            if arms["new_learned"]["standard"]["new_days"]<30:
                failures.append("new_days")
            failures.extend(k for k,v in g0["bounds"].items() if v["low"]<=0)
    return failures


def run():
    code=version()
    m.check(load(e.ROOT/"audit.json")["source"]==m.digest(e.ROOT/"result.json"),"Invalid historical check")
    baseline=load(e.ROOT/"result.json")["groups"]["prints"]
    events,fetch,total=prepare()
    groups={}
    daily=[]
    orders=[]
    count=0
    for sc in e.RULES:
        arms={}
        pnl={}
        for arm,(kind,policy) in ARMS.items():
            runs,n=accounts(events,kind,policy,sc,fetch)
            count+=n
            scores=arms[arm]={}
            for tag,acc in runs.items():
                stats=scores[tag]=e.z.describe(acc)
                if kind=="original":
                    ref=baseline[sc]["arms"][policy]["500"][tag]
                    for k in ("net","gross","fees","slippage","filled","submitted","drawdown_pct","halt"):
                        m.check(ref[k]==stats[k],"Changed reference "+k)
                stats["new_days"]=sum("original" not in events[d] for d,*_ in acc.ledger)
                daily.extend((sc,arm,tag,d,v) for d,v in acc.daily.items())
                txs={d:tx for d,t,k,cap,tx in acc.ledger}
                for d,t,k,_,_,_,cap,filled,net in acc.orders:
                    tx=txs.get(d)
                    orders.append((sc,arm,tag,d,t,k,cap,int(filled),tx.paid if tx else 0.,net,tx.reason if tx else ""))
            pnl[arm]=np.asarray(list(runs["standard"].daily.values()))
        bounds={}
        for name in ("ten","hour"):
            pair=e.r.perf.bootstrap(pnl["new_learned"],pnl["new_"+name])
            bounds["vs_cash"]=pair["vs_cash"]
            bounds["vs_"+name]=pair["vs_price"]
        bounds["increment"]=e.r.perf.bootstrap(pnl["either_learned"],pnl["original_learned"])["vs_price"]
        groups[sc]=dict(arms=arms,bounds=bounds)
        print(sc,[round(a["standard"]["net"],2) for a in arms.values()],flush=True)
    m.save_csv(ROOT/"daily.csv","scenario arm tag day net",daily)
    m.save_csv(ROOT/"orders.csv","scenario arm tag day minute asset cap filled paid net reason",orders)
    failures=evaluate(groups)
    m.check(code==version(),"Changed evidence")
    result=dict(code=code,groups=groups,checked=count,new_prints=total,distinct=fetch.cache_info().currsize,
                passed=not failures,failures=failures,files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(count,failures)


if __name__=="__main__":
    m.lower_priority()
    run()
