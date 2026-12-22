"""One USDC account per selection rule. All legs use one shared pre-entry budget."""
import math
import numpy as np
from execution108 import m,r,s,a,o,q,WINDOWS,order
from check108 import match,transaction

ARMS=("worst","four","all","btc")


def choose(arm,ev):
    m.check(len(ev["rank"])>=4 and len(ev["rank"])==len(set(ev["rank"])) and
            set(ev["rank"]).issubset(m.ASSETS),"Bad eligible assets")
    return {"worst":ev["rank"][:1],"four":ev["rank"][:4],"all":m.ASSETS,"btc":["BTC"]}[arm]


def checked(book,t,cap,scenario):
    rule=WINDOWS[scenario]
    tx=order(book,t,cap,rule)
    other=transaction(book,t,cap,rule)
    m.check(bool(tx)==bool(other),"Inconsistent liquidity")
    if tx:
        fields,reason,marks=other
        m.check(reason==tx.reason,"Stop mismatch")
        for field,v in fields.items():
            match(v,getattr(tx,field))
        np.testing.assert_allclose(tx.marks,marks,atol=1e-7,rtol=0.)
    return tx


def execute(acc,day,ev,fetch):
    acc.daily[day]=0.
    if not ev or acc.halt or day in acc.excluded:
        return
    assets=choose(acc.arm,ev)
    budget=min(o.f.TICKET,acc.cash*o.f.PLAN["limit"])
    cap=budget/len(assets)
    if cap<o.f.PLAN["minimum_submitted"]:
        acc.halt="capital "+day
        return
    at=ev["minute"]
    marks=np.zeros(1440)
    held=[]
    for asset in assets:
        tx=fetch(day,asset,cap,acc.scenario)
        acc.orders.append((day,at,asset,1.,0.,0.,cap,tx is not None,tx.net if tx else 0.))
        if not tx:
            continue
        acc.ledger.append((day,at,asset,cap,tx))
        held.append(tx)
        marks[tx.first:tx.last+1]+=tx.marks
        marks[tx.last+1:]+=tx.net
    if not held:
        return
    m.check(math.fsum(t.paid for t in held)<=budget+1e-9 and budget<=acc.cash,"Budget exceeded")
    equity=acc.cash+marks
    peaks=np.maximum.accumulate(np.r_[acc.peak,equity])[1:]
    acc.peak=float(peaks[-1])
    acc.drawdown=max(acc.drawdown,float((1-equity/peaks).max()))
    start=acc.cash
    acc.cash+=math.fsum(t.net for t in held)
    acc.daily[day]=acc.cash-start
    match(acc.cash,equity[-1])
    if any(t.left for t in held):
        acc.halt="inventory "+day
    elif acc.drawdown>=q.HALT:
        acc.halt="drawdown "+day


def replay(days,events,fetch):
    def run(arm,sc,omit):
        account=q.Account(arm,sc,excluded=omit,diagnostics=False)
        for day in days:
            execute(account,day,events.get(day),fetch)
        return account
    accounts={}
    for arm in ARMS:
        for sc in o.SCENARIOS:
            main=run(arm,sc,())
            accounts[arm,sc,"standard"]=main
            omit=tuple(sorted(main.daily,key=main.daily.get,reverse=True)[:3])
            accounts[arm,sc,"ex3"]=run(arm,sc,omit)
            if r.OUTLIER in days:
                accounts[arm,sc,"without_oct10"]=run(arm,sc,(r.OUTLIER,))
    return accounts


def describe(accounts,ref):
    result={}
    for sc in o.SCENARIOS:
        arms={}
        for arm in ARMS:
            arms[arm]={kind:dict(**acc.summary(),omitted=list(acc.excluded),
                stops=sum(t.reason=="risk" for *_,t in acc.ledger),oct10=acc.daily.get(r.OUTLIER))
                for (name,k,kind),acc in accounts.items() if arm==name and k==sc}
        m.check(arms["worst"]==ref[sc]["arms"]["immediate"],"Different 104 control")
        bounds=r.perf.bootstrap(*(list(accounts[k,sc,"standard"].daily.values()) for k in ("four","worst")))
        bounds["vs_worst"]=bounds.pop("vs_price")
        result[sc]=dict(arms=arms,bounds=bounds)
    return result


def failures(groups):
    issues=[]
    for name,row in groups["combined"]["normal"]["bounds"].items():
        if row["low"]<=0:
            issues.append(name)
    for block,group in groups.items():
        for sc,res in group.items():
            chosen=res["arms"]["four"]
            if chosen["standard"]["net"]<=res["arms"]["worst"]["standard"]["net"]:
                issues.append(block+"/"+sc+"/vs_worst")
            if block=="combined" and chosen["standard"]["active_days"]<30:
                issues.append(sc+"/sample")
            for kind,stats in chosen.items():
                if stats["halt"] or stats["residual"] or stats["net"]<=0:
                    issues.append(block+"/"+sc+"/"+kind)
    return issues
