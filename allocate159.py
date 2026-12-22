"""Simultaneous spot orders with an allocation set before seeing any fills."""
import math
import numpy as np
import markets142 as data
import capacity158 as prev
import score142 as old
from markets142 import e,m,LOAD,WINDOWS

ROOT=m.BASE/"reports/allocate159"
POLICIES=("one","four","liquidity")
ARMS=tuple(screen+"_"+policy for screen in ("all","regime") for policy in POLICIES)
PRIMARY="regime_liquidity"


def version():
    return dict(prev.version(),**{k:m.digest(m.BASE/k) for k in ("plan159.json","allocate159.py",
        "score142.py","markets142.py","portfolio142.py","reports/markets142/result.json",
        "reports/markets142/audit.json","reports/capacity158/result.json","reports/capacity158/audit.json",
        "reports/selection110/selection.json","candles92.py")})


def forecast(bars):
    m.check(bars.shape==(5,8) and np.isfinite(bars).all() and (bars[:,5]>=bars[:,7]).all()
            and (bars[:,7]>=0).all(),"Expected five closed minutes")
    return float(np.median(bars[:,7])*.01)


def prepare(events,decisions):
    sha=LOAD(data.sale.p.b.h.archive.ROOT/"signals.json")["archives"]
    out={}
    for d,entry in events.items():
        rank=entry["rank"][:4]
        at=entry["minute"]
        row=decisions[d,"regime"]
        m.check(len(set(rank))==4 and (int(row["minute"]),row["asset"])==(at,rank[0]),"Different model clock")
        raw,source=m.candles(d,rank[0])
        m.check(sha[data.sale.p.b.h.archive.usdc28.name(rank[0],d[:7])]==source,"Unexpected candle source")
        bars=raw[at-5:at]
        out[d]=dict(rank=rank,minute=at,take=int(row["take"]),estimate=forecast(bars),flow=bars[:,7].tolist())
    m.check(len(out)==55 and sum(v["take"] for v in out.values())==36,"Frozen screen mismatch")
    return out


def allocate(policy,budget,estimate):
    m.check(policy in POLICIES and np.isfinite(estimate) and estimate>=0 and 1500<=budget<=2000,"Invalid allocation")
    if policy=="one":
        return (budget,)
    if policy=="four":
        return (budget/4,)*4
    first=min(budget,max(budget/4,estimate))
    if budget-first<375:
        return (budget,)
    return (first,)+((budget-first)/3,)*3


def apply(acc,d,event,fetch):
    acc.daily[d]=0.
    if not event or acc.halt or d in acc.excluded:
        return
    policy=acc.arm.split("_")[1]
    cash=acc.cash
    budget=min(2000.,cash*.2)
    tickets=allocate(policy,budget,event["estimate"])
    ranks=event["rank"][:len(tickets)]
    m.check(len(set(ranks))==len(tickets) and min(tickets)>=125 and
            abs(math.fsum(tickets)-budget)<1e-8 and budget<=cash,"Unfunded allocation")
    marks=np.zeros(1440)
    held=[]
    for asset,cap in zip(ranks,tickets,strict=True):
        tx=fetch(d,asset,cap,acc.scenario,"learned")
        at=event["minute"]
        acc.orders.append((d,at,asset,1.,0.,0.,cap,tx is not None,tx.net if tx else 0.))
        if not tx:
            continue
        m.check(0<tx.paid<=cap and len(tx.marks)==tx.last-tx.first+1,"Bad fill")
        held.append(tx)
        acc.ledger.append((d,at,asset,cap,tx))
        marks[tx.first:tx.last+1]+=tx.marks
        marks[tx.last+1:]+=tx.net
    equity=cash+marks
    peak=np.maximum.accumulate(np.r_[acc.peak,equity])[1:]
    acc.peak=float(peak[-1])
    acc.drawdown=max(acc.drawdown,float((1-equity/peak).max()))
    acc.cash=cash+math.fsum(tx.net for tx in held)
    acc.daily[d]=acc.cash-cash
    e.match(acc.cash,equity[-1])
    if any(tx.left for tx in held):
        acc.halt="inventory "+d
    elif acc.drawdown>=e.q.HALT:
        acc.halt="drawdown "+d


def verify(acc,days,events):
    # Independent ticket calculation and incremental minute equity reconstruction.
    cash=peak=10000.
    dd=0.
    halt=""
    policy=acc.arm.split("_")[1]
    orders=iter(acc.orders)
    fills=iter(acc.ledger)
    for d in days:
        if halt or d not in events or d in acc.excluded:
            e.match(acc.daily[d],0.)
            continue
        ev=events[d]
        total=min(1.,cash/10000)*2000
        extra=0.
        if policy=="four":
            extra=total*.75
        elif policy=="liquidity":
            available=sorted(ev["flow"])[2]/100
            if available<=total-375:
                extra=min(.75*total,total-available)
        amounts=[total-extra]+([extra/3]*3 if extra else [])
        increments=np.zeros(1440)
        spent=net=0.
        for asset,expected in zip(ev["rank"][:len(amounts)],amounts,strict=True):
            order=next(orders)
            m.check(order[:3]==(d,ev["minute"],asset),"Order clock mismatch")
            e.match(order[6],expected)
            if not order[7]:
                e.match(order[-1],0.)
                continue
            day,at,k,cap,tx=next(fills)
            m.check((day,at,k)==order[:3],"Unexpected position")
            e.match(cap,expected)
            spent+=tx.paid
            value=tx.gross-tx.fees-tx.slip
            e.match(value,order[-1])
            net+=value
            increments[tx.first:tx.last+1]+=np.diff(np.r_[0.,tx.marks])
            if tx.left:
                halt="inventory "+d
        m.check(spent<=total+1e-7,"Excess spend")
        path=cash+np.cumsum(increments)
        high=np.maximum.accumulate(np.maximum(peak,path))
        dd=max(dd,float(((high-path)/high).max()))
        peak=float(high[-1])
        cash+=net
        e.match(path[-1],cash)
        e.match(acc.daily[d],net)
        if not halt and dd>=.02:
            halt="drawdown "+d
    m.check(halt==acc.halt and next(orders,None) is None and next(fills,None) is None,"Unmatched record")
    for x,y in ((cash,acc.cash),(dd,acc.drawdown),(peak,acc.peak)):
        e.match(x,y)


def runs(days,raw,fetch,arm,sc):
    m.check(arm in ARMS,"Bad policy")
    events={d:v for d,v in raw.items() if arm.startswith("all_") or v["take"]}
    def replay(omit=()):
        acc=e.q.Account(arm,sc,excluded=omit,diagnostics=False)
        for day in days:
            apply(acc,day,events.get(day),fetch)
        verify(acc,days,events)
        return acc
    main=replay()
    skip=tuple(sorted(main.daily,key=main.daily.get,reverse=True)[:3])
    paths=dict(standard=main,ex3=replay(skip))
    if e.r.OUTLIER in days:
        paths["without_oct10"]=replay((e.r.OUTLIER,))
    return paths
