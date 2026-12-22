"""At a common clock, create equal cash orders, each with its own risk exit."""
from collections import Counter
import json
from functools import lru_cache
import numpy as np
from tape71 import tape
import source154 as src
from source154 import ROOT,m,q,TEST,LOAD,old
from score153 import e,s,u,z,CLOCK,COSTS

MAIN="transfer"
CONTROL="mechanical"


def version():
    return dict(src.version(),**{k:m.digest(m.BASE/k) for k in ("basket154.py","reports/transfer154/manifest.json")})


def read():
    info=LOAD(ROOT/"manifest.json")
    assets,days=src.selection()
    m.check(info["code"]==src.version() and info["assets"]==assets and info["days"]==days,"Incomplete transfer")
    table={(r["day"],r["asset"],r["kind"]):r for r in info["records"]}
    required={(day,k,kind) for day in days for k in assets
              for kind in (("trades","1m") if day.startswith("2026-12") else ("trades",))}
    m.check(len(table)==len(info["records"]) and set(table)==required,"Missing data")
    return assets,days,table


def books(assets,days,records):
    monthly=LOAD(old.ROOT/"months.json")
    m.check(monthly["selection"]==m.digest(old.ROOT/"selection.json"),"Selection drift")
    refs={(r["asset"],r["day"]):r for r in monthly["records"]}
    result={}
    total=0
    @lru_cache(1)
    def month(k,d):
        info,raw=old.bars(k,d)
        m.check(info==refs[k,d],"Changed month")
        return raw
    for k in assets:
        for day in days:
            if day.startswith("2026-12"):
                item=records[day,k,"1m"]
                path=src.CACHE/f"{k}USDC-1m-{day}.zip"
                raw,sha=src.candles92.unpack(path.read_bytes(),path.with_suffix(".zip.CHECKSUM").read_bytes(),path,day)
                m.check(item["sha"]==sha,"Wrong candle file")
            else:
                raw=month(k,day[:7])[int(day[-2:])-1]
            record=records[day,k,"trades"]
            data=tape(record,raw)
            total+=len(data)
            result[day,k]=e.o.f.Market(data,raw[:,3])
        print(k,total,flush=True)
    return result,total


def available():
    triggers=q.read()
    _,adjusted=z.adjusted()
    clocks={}
    for d,day in enumerate(TEST):
        if 200 not in triggers[day]:
            continue
        t,_=triggers[day][200]
        chosen=np.flatnonzero(adjusted[d,...,0].max(axis=1)>0)
        clocks[day]={MAIN:[int(CLOCK[j]) for j in chosen if CLOCK[j]>=t],CONTROL:[t]}
    return clocks


def combined(legs):
    first=min(tx.first for tx in legs)
    end=max(tx.last for tx in legs)
    marks=np.zeros(end-first+1)
    for tx in legs:
        m.check(tx.first==first and len(tx.marks)==tx.last-first+1,"Bad minute axis")
        marks[:len(tx.marks)]+=tx.marks
        marks[len(tx.marks):]+=tx.net
    e.match(marks[-1],sum(tx.net for tx in legs))
    return end,marks


def replay(arm,assets,cost,clocks,execute,excluded=()):
    members=assets if arm in (MAIN,CONTROL) else [arm]
    acc=e.q.Account(arm,cost,excluded=excluded,diagnostics=False)
    groups=Counter()
    for day in TEST:
        initial=acc.cash
        acc.daily[day]=0.
        if acc.halt or day in excluded or day not in clocks:
            continue
        locked=-1
        for t in clocks[day][CONTROL if arm==CONTROL else MAIN]:
            if t<=locked:
                continue
            cap=min(500.,acc.cash*.05)/len(members)
            legs=[]
            for asset in members:
                tx=execute(day,t,asset,cap,cost)
                acc.orders.append((day,t,asset,0.,0.,0.,cap,tx is not None,0. if tx is None else tx.net))
                if tx:
                    m.check(tx.paid<=cap and tx.first>t and tx.trigger<=t+60,"Bad execution")
                    acc.ledger.append((day,t,asset,cap,tx))
                    legs.append(tx)
            if not legs:
                continue
            groups[day]+=1
            locked,marks=combined(legs)
            values=acc.cash+marks
            peaks=np.maximum.accumulate(np.r_[acc.peak,values])[1:]
            acc.peak=float(peaks[-1])
            acc.drawdown=max(acc.drawdown,float((1-values/peaks).max()))
            acc.cash+=marks[-1]
            if any(tx.left for tx in legs) or acc.drawdown>=.02:
                acc.halt=("inventory" if any(tx.left for tx in legs) else "drawdown")+" "+day
                break
        acc.daily[day]=acc.cash-initial
    return acc,sum(groups.values())


def describe(acc,n,assets):
    stats=s.describe(acc)
    stats["batches"]=n
    stats["utilization"]=stats["paid"]/sum(r[6] for r in acc.orders) if acc.orders else None
    stats["contribution"]={k:sum(tx.net for _,_,asset,_,tx in acc.ledger if k==asset) for k in assets}
    e.match(stats["net"],sum(stats["contribution"].values()))
    return stats


def failures(groups,assets,bounds):
    errors=[]
    for sc in COSTS:
        for kind,stats in groups[sc][MAIN].items():
            if stats["halt"] or stats["residual"] or stats["net"]<=0:
                errors.append(sc+"/"+kind)
    if groups["normal"][MAIN]["full"]["active_days"]<30:
        errors.append("sample")
    if sum(groups["normal"][k]["full"]["net"]>0 for k in assets)<=len(assets)//2:
        errors.append("breadth")
    for label,result in bounds.items():
        if result["low"]<=0:
            errors.append(label)
    return errors


def run():
    code=version()
    assets,days,records=read()
    clocks=available()
    m.check(list(clocks)==days,"Unexpected event days")
    markets,total=books(assets,days,records)
    @lru_cache(None)
    def execute(day,t,k,cap,sc):
        return s.audit.checked(markets[day,k],cap,e.RULES[sc],"hour",(day,t,k),{},None)
    output={}
    orders=[]
    daily=[]
    for cost in COSTS:
        groups=output[cost]={}
        for arm in ([MAIN,CONTROL,*assets] if cost=="normal" else [MAIN,CONTROL]):
            groups[arm]={}
            skip=()
            for kind in ("full","ex3"):
                acc,n=replay(arm,assets,cost,clocks,execute,skip)
                groups[arm][kind]=describe(acc,n,assets)
                orders.extend((cost,arm,kind,d,t,k,cap,int(filled),net) for d,t,k,_,_,_,cap,filled,net in acc.orders)
                daily.extend((cost,arm,kind,d,v) for d,v in acc.daily.items())
                skip=tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3])
            print(cost,arm,[round(v["net"],2) for v in groups[arm].values()],flush=True)
    def net_series(arm):
        return [v for sc,a,k,d,v in daily if (sc,a,k)==("normal",arm,"full")]
    bounds=e.r.perf.bootstrap(net_series(MAIN),net_series(CONTROL))
    bounds["vs_mechanical"]=bounds.pop("vs_price")
    m.check(code==version(),"Changed evidence")
    m.save_csv(ROOT/"orders.csv","cost arm kind day minute asset budget filled net",orders)
    m.save_csv(ROOT/"daily.csv","cost arm kind day net",daily)
    errors=failures(output,assets,bounds)
    result=dict(code=code,assets=assets,prints=total,distinct=execute.cache_info().currsize,groups=output,
        bounds=bounds,errors=errors,passed=not errors,reference=LOAD(q.ROOT/"result.json")["groups"]["normal"]["gated"],
        files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(errors)


if __name__=="__main__":
    m.lower_priority()
    run()
