"""Paired virtual accounts to distinguish the timing and asset selection effects of breadth."""
import csv
import json
import numpy as np
import breadth117 as b
from breadth117 import z,s,m,a,d,o,CALENDAR
from score117 import K

ROOT=m.BASE/"reports/cross118"
SPEC=json.loads((m.BASE/"plan118.json").read_text())
CLOCKS=("simple","relative","absolute60")
SELECT=("drop","prob")
ARMS=tuple(t+"_"+k for t in CLOCKS for k in SELECT)
PRIMARY="relative_prob"
COMPARISONS=("simple_drop","relative_drop","simple_prob")
FLOOR=.003


def standard(ret,vol):
    m.check(ret.shape==vol.shape and np.isfinite([ret,vol]).all() and (vol>=0).all(),"Bad movements")
    return -ret.astype(float)/np.maximum(FLOOR,vol.astype(float))


def build(p,cut,drop):
    m.check(drop.shape==p.shape and p.shape[-1]==8 and ((p>=0)&(p<=1)).all(),"Wrong grid")
    clocks={"simple":(drop>=2.).sum(-1)>=4}
    clocks.update({key:b.admit(p,cut,key) for key in z.ARMS})
    return clocks,{"prob":p.argmax(-1),"drop":drop.argmax(-1)}


def read():
    info=a.ready94.load(z.ROOT/"breadth.json")
    m.check(info["code"]==m.digest(m.BASE/"breadth117.py") and
            info["orders"]==m.digest(z.ROOT/"breadth.csv") and
            info["audit"]==m.digest(z.ROOT/"audit.json"),"Changed baseline")
    with (z.ROOT/"breadth.csv").open(newline="") as src:
        reference=list(csv.DictReader(src))
    x,y,net,limits=z.inputs()
    fields=d.predictors()[z.u.START:,:K]
    drop=standard(fields[...,d.LOCAL.index("r15")],fields[...,d.LOCAL.index("vol4h")])
    clocks,picks=build(x[...,3],limits[:,1],drop)
    return x,y,net,clocks,picks,drop,reference,info["arms"]


def scores(valid,selected):
    """Only mark the selected asset. A negative drop is still a valid ranking on a model clock."""
    out=np.zeros((o.N,d.W))
    t=np.flatnonzero(valid)
    out[t,selected[t]]=1.
    return out


def replay(days,x,clocks,picks,files,omit=None):
    accounts={(k,sc):s.sim.q.Account(k,sc,diagnostics=False,excluded=() if omit is None else omit[k,sc])
              for k in ARMS for sc in o.SCENARIOS}
    for i,day in enumerate(days):
        cache={}
        def market(k):
            if k not in cache:
                cache[k]=s.sim.tape.read(day,m.ASSETS[k],files)
            return cache[k]
        prob,ref=[np.pad(x[i,...,j],((0,o.N-K),(0,0))) for j in (3,5)]
        for arm in ARMS:
            clock,selector=arm.split("_")
            score=scores(clocks[clock][i],picks[selector][i])
            for sc in o.SCENARIOS:
                acc=accounts[arm,sc]
                offset=len(acc.orders)
                first=len(acc.ledger)
                acc.day(day,score,prob,ref,market,lambda k,t,state:s.sim.hold(t,state))
                fills={minute:tx for _,minute,_,_,tx in acc.ledger[first:]}
                for _,minute,asset,_,_,_,cap,executed,_ in acc.orders[offset:]:
                    tx=fills.get(minute)
                    k=m.ASSETS.index(asset)
                    m.check(executed==(tx is not None) and score[minute//o.f.STEP,k]==1.,"Wrong candidate")
                    s.verify(market(k),minute,cap,sc,tx)
    return accounts


def compare(net,i,j,picks):
    if not len(i):
        return dict(n=0)
    prob=picks["prob"][i,j]
    drop=picks["drop"][i,j]
    chosen=net[i,j,prob]
    other=net[i,j,drop]
    peers=(net[i,j].sum(1)-chosen)/(d.W-1)
    same=net.mean(1)[i,prob]
    def delta(base):
        daily=np.bincount(i,weights=chosen-base,minlength=len(net))
        return s.sim.perf.bootstrap(daily,np.zeros_like(daily))["vs_cash"]
    return dict(n=len(i),days=len(np.unique(i)),different=int((prob!=drop).sum()),
                model_mean=float(chosen.mean()),drop_mean=float(other.mean()),
                peers_mean=float(peers.mean()),same_asset_day=float(same.mean()),
                sum_vs_drop=delta(other),sum_vs_peers=delta(peers),sum_vs_day=delta(same))


def matched(days,net,clocks,picks,main):
    result={}
    for clock,ok in clocks.items():
        orders=main[clock+"_prob","normal"].orders
        i=np.array([days.index(t[0]) for t in orders],dtype=int)
        j=np.array([t[1]//o.f.STEP for t in orders],dtype=int)
        active=np.flatnonzero(ok.any(1))
        first=ok[active].argmax(1)
        result[clock]=dict(slots=int(ok.sum()),active_days=len(active),
            common_simple_days=int((ok.any(1)&clocks["simple"].any(1)).sum()),
            common_simple_slots=int((ok&clocks["simple"]).sum()),
            at_orders=compare(net,i,j,picks),first_daily=compare(net,active,first,picks))
    return result


def baseline(period,main,alt,reference,base):
    for clock in z.ARMS:
        for sc in o.SCENARIOS:
            key=clock+"_prob",sc
            orig=base[clock][period][sc]
            m.check(all(orig[k]==v for k,v in main[key].summary().items())
                    and alt[key].summary()["net"]==orig["ex3"],"Baseline changed")
            rows=[row for row in reference if (row["arm"],row["period"],row["scenario"])==(clock,period,sc)]
            for row,tx in zip(rows,main[key].orders,strict=True):
                m.check((row["day"],int(row["minute"]),row["asset"])==tx[:3] and
                        float(row["net"])==tx[-1] and float(row["p_clear"])==tx[4],"Unmatched order")


def evaluate(name,sl,files,data,orders,daily):
    x,y,net,clocks,picks,drop,reference,base=data
    days=CALENDAR[sl]
    masks={k:v[sl] for k,v in clocks.items()}
    select={k:v[sl] for k,v in picks.items()}
    args=days,x[sl],masks,select,files
    main=replay(*args)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
    alt=replay(*args,omit=skip)
    baseline(name,main,alt,reference,base)
    check=matched(days,net[sl],masks,select,main)
    passed=True
    scenarios={}
    for sc in o.SCENARIOS:
        def returns(arm):
            return list(main[arm,sc].daily.values())
        bounds={}
        for arm in COMPARISONS:
            pair=s.sim.perf.bootstrap(returns(PRIMARY),returns(arm))
            bounds["vs_cash"]=pair["vs_cash"]
            bounds["vs_"+arm]=pair["vs_price"]
        arms={}
        for arm in ARMS:
            summary=dict(omitted=skip[arm,sc])
            for label,group in (("all",main),("ex3",alt)):
                acc=group[arm,sc]
                stats=acc.summary()
                summary[label]=stats
                if arm==PRIMARY:
                    passed=passed and stats["active_days"]>=30 and stats["net"]>0 and not (
                        stats["halt"] or stats["residual"])
                fills={(day,minute):tx for day,minute,_,_,tx in acc.ledger}
                for day,minute,asset,_,p,prior,cap,filled,cash in acc.orders:
                    idx=CALENDAR.index(day),minute//o.f.STEP,m.ASSETS.index(asset)
                    tx=fills.get((day,minute))
                    paid=tx.paid if tx else 0.
                    if sc=="normal":
                        s.check108.match(paid,min(cap,s.TICKET*y[idx][1]))
                    orders.append((name,sc,arm,label,day,minute,asset,p,drop[idx],cap,paid,filled,cash))
                daily.extend((name,sc,arm,label,day,v) for day,v in acc.daily.items())
            arms[arm]=summary
        if sc=="normal":
            passed=passed and all(r["low"]>0 for r in bounds.values())
        scenarios[sc]=dict(bounds=bounds,arms=arms)
    return dict(passed=bool(passed),matches=check,scenarios=scenarios)


def version():
    return dict(z.r.version(),**{k:m.digest(m.BASE/k) for k in ("plan118.json","cross118.py","breadth117.py",
         "score117.py","periodic27_data.py","reports/rank117/breadth.json","reports/rank117/thresholds.json",
         "account95.py","check108.py","performance95.py","simulate100.py","plan100.json","positions95.py","tape100.py")})


def run():
    code=version()
    data=read()
    ROOT.mkdir(exist_ok=True,parents=True)
    files=s.sim.tape.manifest()
    orders=[]
    daily=[]
    results={}
    for name,sl in s.PERIODS.items():
        results[name]=evaluate(name,sl,files,data,orders,daily)
        print(name,{k:round(row["all"]["net"],2)
                    for k,row in results[name]["scenarios"]["normal"]["arms"].items()},flush=True)
    m.save_csv(ROOT/"orders.csv","period scenario arm sample day minute asset p_clear drop cap paid filled net",orders)
    m.save_csv(ROOT/"daily.csv","period scenario arm sample day net",daily)
    m.check(version()==code,"Changed sources")
    report=dict(passed=all(v["passed"] for v in results.values()),periods=results,code=code,
                files={f:m.digest(ROOT/f) for f in ("orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
