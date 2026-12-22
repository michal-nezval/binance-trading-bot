"""Audit one fixed calendar against two broad3 controls before comparing incremental returns."""
import json
import numpy as np
import isolated140 as i
from isolated140 import e,m,a,ROOT,ARMS,WINDOWS


def version():
    return dict(i.version(),**{k:m.digest(m.BASE/k) for k in ("score140.py","reports/isolated140/signals.json")})


def accounts(days,events,arm,scenario,fetch):
    base=arm.removesuffix("_ml")
    policy="learned" if arm!=base else "hour"
    signals={}
    for d in days:
        v=events[d].get(base)
        signals[d]=dict(signal=dict(immediate=v[0],asset=m.ASSETS[v[1]]) if v else None)
    def replay(skip=()):
        def trade(day,t,budget,sc):
            return fetch(day,t,events[day][base][1],budget,sc,policy)
        return e.z.replay(signals,trade,500,scenario,skip)
    full=replay()
    omit=sorted(full.daily,key=full.daily.get,reverse=True)[:3]
    # The 111 ledger checker expects 3 dates even when the remaining best date is flat.
    runs=dict(standard=full,ex3=replay(omit))
    count=e.capacity.verify(signals,{("500",scenario,k):v for k,v in runs.items()})
    return runs,count


def assess(groups,bounds,independent):
    errors=[]
    if independent<30:
        errors.append("independent_days")
    for w,scenarios in groups.items():
        for sc,arms in scenarios.items():
            for tag in ("standard","ex3"):
                standalone,combined,broad=(arms[name][tag] for name in ("isolated","either","shock"))
                if standalone["net"]<=0:
                    errors.append("/".join((w,sc,tag,"isolated")))
                if combined["net"]<=broad["net"]:
                    errors.append("/".join((w,sc,tag,"increment")))
                if any(r["halt"] or r["residual"] for r in (standalone,combined)):
                    errors.append("/".join((w,sc,tag,"halt")))
    errors.extend(k for k,v in bounds.items() if v["low"]<=0)
    return errors


def run():
    initial=i.version()
    original=m.digest(ROOT/"signals.csv") if (ROOT/"signals.csv").exists() else None
    events,x=i.prepare()
    code=version()
    m.check(initial==i.version() and (not original or original==m.digest(ROOT/"signals.csv")),"Changed signals")
    m.check(a.ready94.load(e.ROOT/"audit.json")["source"]==m.digest(e.ROOT/"result.json"),"Invalid controls")
    reference=a.ready94.load(e.ROOT/"result.json")["groups"]["prints"]
    models=a.ready94.load(i.sale.FIT)["models"]
    files=e.r.tape.manifest()
    books={}
    for d,g in events.items():
        for k in sorted({k for t,k in g.values()}):
            books[d,k]=e.r.tape.read(d,m.ASSETS[k],files)
    cache={}
    def fetch(day,t,k,cap,sc,policy):
        key=day,t,k,cap,sc,policy
        if key not in cache:
            cache[key]=e.checked(books[day,k],cap,e.RULES[sc],policy,(day,t,m.ASSETS[k]),x,models)
        return cache[key]
    groups={}
    orders=[]
    daily=[]
    checked=0
    bounds={}
    independent=0
    for w,days in WINDOWS.items():
        groups[w]={}
        for sc in e.RULES:
            results=groups[w][sc]={}
            pnl={}
            for arm in ARMS:
                runs,n=accounts(days,events,arm,sc,fetch)
                checked+=n
                results[arm]={}
                for tag,acc in runs.items():
                    stats=results[arm][tag]=e.z.describe(acc)
                    if w=="combined" and arm in ("shock","shock_ml"):
                        ref=reference[sc]["arms"]["hour" if arm=="shock" else "learned"]["500"][tag]
                        m.check(all(ref[k]==v for k,v in stats.items()),"Changed 135 baseline")
                    orders.extend((w,sc,arm,tag,d,t,k,cap,int(filled),net) for d,t,k,_,_,_,cap,filled,net in acc.orders)
                    daily.extend((w,sc,arm,tag,d,net) for d,net in acc.daily.items())
                pnl[arm]=np.asarray(list(runs["standard"].daily.values()))
                if (w,sc,arm)==("combined","normal","isolated"):
                    independent=sum("shock" not in events[entry[0]] for entry in runs["standard"].ledger)
            if (w,sc)==("combined","normal"):
                pair=e.r.perf.bootstrap(pnl["isolated"],pnl["btc"])
                bounds=dict(vs_cash=pair["vs_cash"],vs_btc=pair["vs_price"],
                    increment=e.r.perf.bootstrap(pnl["either"],pnl["shock"])["vs_price"])
            print(w,sc,{arm:round(results[arm]["standard"]["net"],2) for arm in ARMS},flush=True)
    m.save_csv(ROOT/"orders.csv","window scenario arm tag day minute asset budget filled net",orders)
    m.save_csv(ROOT/"daily.csv","window scenario arm tag day net",daily)
    errors=assess(groups,bounds,independent)
    hashes={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv","signals.csv")}
    result=dict(code=code,groups=groups,independent=independent,bounds=bounds,checked=checked,
                distinct=len(cache),passed=not errors,errors=errors,files=hashes)
    m.check(version()==code,"Changed script")
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(bounds,independent,checked,len(errors))


if __name__=="__main__":
    m.lower_priority()
    run()
