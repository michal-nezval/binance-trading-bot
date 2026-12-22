"""Evaluate the frozen classifier and net forecast on each later USDC first drop."""
import json
import numpy as np
import audit99
import learn106 as l
from learn106 import ROOT,m,o,s,p,r,a


def replay(events,markets,forecasts):
    # The two arms share an entry clock. The filter can only veto an immediate entry.
    empty=np.zeros((o.N,len(m.ASSETS)))
    def run(arm,scenario,excluded=()):
        acc=r.q.Account(arm,scenario,excluded=excluded,diagnostics=False)
        for day,item in events.items():
            signal=item["signal"]
            score=empty
            if signal and (arm=="immediate" or forecasts[day][0]>0):
                score=empty.copy()
                score[signal["immediate"]//5,m.ASSETS.index(signal["asset"])]=1.
            acc.day(day,score,empty,empty,lambda k:markets[day],r.hour)
        return acc
    accounts={}
    for sc in o.SCENARIOS:
        for arm in ("learned","immediate"):
            full=run(arm,sc)
            omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
            accounts[arm,sc,"standard"]=full
            accounts[arm,sc,"ex3"]=run(arm,sc,omit)
            if r.OUTLIER in events:
                accounts[arm,sc,"without_oct10"]=run(arm,sc,(r.OUTLIER,))
    return accounts


def audit(accounts,events,markets,forecasts):
    checked=0
    for (arm,sc,_),acc in accounts.items():
        cash=r.q.INITIAL
        orders=iter(acc.orders)
        trades=iter(acc.ledger)
        for day,row in events.items():
            signal=row["signal"]
            net=0.
            if signal and day not in acc.excluded and (arm=="immediate" or forecasts[day][0]>0):
                cap=min(o.f.TICKET,cash*o.f.PLAN["limit"])
                minute=signal["immediate"]
                order=next(orders)
                m.check(order[:3]==(day,minute,signal["asset"]),"Wrong entry")
                audit99.match(order[6],cap)
                fill=audit99.reprice(markets[day],sc,minute,cap)
                m.check(bool(fill)==order[7],"Wrong fill status")
                if fill:
                    entry=next(trades)
                    m.check(entry[:3]==order[:3],"Unexpected trade")
                    for field,v in fill.items():
                        audit99.match(getattr(entry[-1],field),v)
                    net=fill["net"]
                    checked+=1
                audit99.match(order[-1],net)
            audit99.match(acc.daily[day],net)
            cash+=net
        m.check(next(orders,None) is None and next(trades,None) is None,"Extra trades")
        audit99.match(acc.cash,cash)
    return checked


def compare(accounts,reference):
    group={}
    for sc in o.SCENARIOS:
        stats={}
        for arm in ("immediate","learned"):
            stats[arm]={kind:dict(**acc.summary(),omitted=list(acc.excluded),
                        stops=sum(t.reason=="risk" for *_,t in acc.ledger),oct10=acc.daily.get(r.OUTLIER))
                        for (name,k,kind),acc in accounts.items() if name==arm and k==sc}
        m.check(stats["immediate"]==reference[sc]["arms"]["immediate"],"Changed 104 baseline")
        bounds=r.perf.bootstrap(*(list(accounts[arm,sc,"standard"].daily.values())
                                  for arm in ("learned","immediate")))
        bounds["vs_immediate"]=bounds.pop("vs_price")
        group[sc]=dict(arms=stats,bounds=bounds)
    return group


def diagnostics(rows,model):
    pred,prob,actual=np.array([row[3:] for row in rows]).T
    metrics=a.reliability(
        prob,actual>0,np.full(len(rows),model["base_probability"]),[row[0] for row in rows])
    metrics.update(mse=float(np.mean((pred-actual)**2)),base_mse=float(np.mean((model["base_net"]-actual)**2)))
    for k,mask in (("all",prob>=0),("at_least_75",prob>=.75),("accepted",pred>0),("rejected",pred<=0)):
        metrics[k]=dict(count=int(mask.sum()),wins=int((actual[mask]>0).sum()),
            average_probability=float(prob[mask].mean()) if mask.any() else None,
            net=float(actual[mask].sum()),expected=float(pred[mask].sum()))
    return metrics


def failures(groups,metrics):
    issues=[]
    for key in ("brier","mse"):
        if metrics[key]>=metrics["base_"+key]:
            issues.append(key)
    for name,row in groups["combined"]["normal"]["bounds"].items():
        if row["low"]<=0:
            issues.append(name)
    for block,group in groups.items():
        for sc,res in group.items():
            pair=res["arms"]
            arm=pair["learned"]
            if arm["standard"]["net"]<=pair["immediate"]["standard"]["net"]:
                issues.append(f"{block}/{sc}/improvement")
            if block=="combined" and arm["standard"]["active_days"]<30:
                issues.append(f"{block}/{sc}/sample")
            for kind,x in arm.items():
                if x["halt"] or x["residual"] or x["net"]<=0:
                    issues.append(f"{block}/{sc}/{kind}")
    return issues


def run():
    data=s.load()
    code=l.version()
    model,forecasts=l.freeze(data)
    reference=a.ready94.load(p.ROOT/"result.json")
    review=a.ready94.load(p.ROOT/"audit.json")
    m.check(reference["inputs"]==p.version() and review["source"]==code["reports/shocks104/result.json"]
            and review["executor"]==code["audit99.py"],"Changed comparison")
    blocks={key:data[key] for key in ("old_usdc","prints")}
    events=blocks["combined"]={**blocks["old_usdc"],**blocks["prints"]}
    m.check(tuple(events)==s.dates(l.FIRST,s.END),"Bad test calendar")
    files=r.tape.manifest()
    older=p.inventory()
    markets={}
    rows=[]
    for day,item in events.items():
        ev=item["signal"]
        if not ev:
            continue
        asset=ev["asset"]
        market=p.original(older[day],ev) if day in older else r.tape.read(day,asset,files)
        markets[day]=market
        np.testing.assert_array_equal(market.close,r.raw_event("USDC",day,ev)[:,3])
        actual=l.value(market,ev["immediate"],asset)
        rows.append((day,ev["immediate"],asset,*forecasts[day],actual))
    metrics=diagnostics(rows,model)
    print("diagnostics",metrics,flush=True)
    m.save_csv(ROOT/"outcomes.csv","day minute asset expected probability realized",rows)
    groups={}
    ledgers={}
    count=0
    for block,items in blocks.items():
        ledgers[block]=accounts=replay(items,markets,forecasts)
        groups[block]=compare(accounts,reference["groups"][block])
        count+=audit(accounts,items,markets,forecasts)
        for sc,entry in groups[block].items():
            stats=entry["arms"]["learned"]
            print(block,sc,stats["standard"]["filled"],*(round(x["net"],3) for x in stats.values()),
                  entry["bounds"]["vs_immediate"],flush=True)
    m.check(l.version()==code and files==r.tape.manifest(),"Sources changed")
    hashes=r.save_ledgers(ledgers,ROOT)
    issues=failures(groups,metrics)
    result=dict(inputs=code,model=m.digest(ROOT/"model.json"),outcomes=m.digest(ROOT/"outcomes.csv"),
            diagnostics=metrics,groups=groups,checked=count,files=hashes,failed=issues,passed=not issues)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print("checked",count,"failed",issues)


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"evaluate106.lock") as locked:
        if locked:
            run()
