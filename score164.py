"""Paired replay of the locked trend and shock schedules on shared capital."""
import json
import math
import joint164 as j
from joint164 import e, m, ROOT, LOAD, WINDOWS, LIMITS, base


def version():
    return dict(j.version(),script164=m.digest(m.BASE/"score164.py"))


def replay(growth,picks,fetch):
    paths={}
    for tags in (("standard","without_oct10"),("ex3",)):
        batch={}
        for w,days in WINDOWS.items():
            for sc in e.RULES:
                for arm in LIMITS:
                    for tag in tags:
                        omit=()
                        if tag=="without_oct10":
                            if "2025-10-10" not in days:
                                continue
                            omit=("2025-10-10",)
                        if tag=="ex3":
                            y=paths[w,sc,arm,"standard"].daily
                            omit=tuple(sorted(y,key=y.get,reverse=True)[:3])
                        batch[w,sc,arm,tag]=e.q.Account(arm,sc,excluded=omit,diagnostics=False)
        for day in WINDOWS["combined"]:
            for (w,sc,arm,tag),acc in batch.items():
                if day in WINDOWS[w]:
                    j.apply(acc,day,growth,picks,fetch)
            if day.endswith("-01-01"):
                print(tags,day,fetch.cache_info().currsize,flush=True)
        paths.update(batch)
    return paths


def run():
    ROOT.mkdir(parents=True,exist_ok=True)
    code=version()
    growth,picks,fetch=j.read()
    paths=replay(growth,picks,fetch)
    ref=LOAD(base.ROOT/"result.json")["groups"]
    groups={}
    daily,orders,decisions,errors=[],[],[],[]
    for key,acc in paths.items():
        w,sc,arm,tag=key
        m.check(list(acc.daily)==list(WINDOWS[w]),"Calendar mismatch")
        j.verify(acc,WINDOWS[w],growth,picks)
        stats=e.z.describe(acc)
        if arm=="alone" and tag!="without_oct10":
            target=ref[w][sc]["2000"]["regime"][tag]
            for k in ("net","gross","fees","slippage","drawdown_pct","paid","filled","active_days"):
                e.match(stats[k],target[k])
            m.check(stats["halt"]==target["halt"],"Control halt mismatch")
        ledger={(d,t,k):tx for d,t,k,_,tx in acc.ledger}
        m.check(len(ledger)==len(acc.ledger),"Duplicate fill")
        for leg,early in (("growth",True),("shock",False)):
            stats[leg]=math.fsum(tx.net for (_,t,_),tx in ledger.items() if (t==15)==early)
        e.match(stats["net"],stats["growth"]+stats["shock"])
        stats["positive_days"]=sum(v>0 for v in acc.daily.values())
        groups.setdefault(w,{}).setdefault(sc,{}).setdefault(arm,{})[tag]=stats
        daily.extend((*key,d,pnl) for d,pnl in acc.daily.items())
        decisions.extend((*key,*item) for item in acc.sales)
        for d,t,k,_,_,_,cap,filled,net in acc.orders:
            tx=ledger.get((d,t,k))
            orders.append((*key,d,t,k,cap,int(filled),net,tx.paid if tx else 0.,tx.reason if tx else "miss",
                           tx.first if tx else -1,tx.last if tx else -1))
        if arm=="reserve" and (stats["net"]<=0 or stats["halt"] or stats["residual"]):
            errors.append("/".join(key))
    for w,costs in groups.items():
        for sc,res in costs.items():
            a,b=(res[arm]["standard"] for arm in ("reserve","alone"))
            if a["net"]<=b["net"] or a["positive_days"]<=b["positive_days"]:
                errors.append(w+"/"+sc)
            print(w,sc,[(arm,round(v["standard"]["net"],2),v["standard"]["active_days"],
                          round(v["ex3"]["net"],2),v["standard"]["halt"]) for arm,v in res.items()],flush=True)
    if groups["combined"]["normal"]["reserve"]["standard"]["active_days"]<30:
        errors.append("sample")
    bounds=e.r.perf.bootstrap(*(list(paths["combined","normal",arm,"standard"].daily.values())
                                for arm in ("reserve","alone")))
    bounds["vs_alone"]=bounds.pop("vs_price")
    errors.extend(k for k,v in bounds.items() if v["low"]<=0)
    header="window cost arm tag day "
    m.save_csv(ROOT/"daily.csv",header+"net",daily)
    m.save_csv(ROOT/"orders.csv",header+"minute asset cap filled net paid reason first last",orders)
    m.save_csv(ROOT/"decisions.csv",header+"minute asset cap reason",decisions)
    m.check(code==version(),"Changed evidence")
    info=dict(code=code,groups=groups,errors=errors,bounds=bounds,
              files={k:m.digest(ROOT/k) for k in ("daily.csv","orders.csv","decisions.csv")})
    m.atomic(ROOT/"result.json",json.dumps(info,indent=2,allow_nan=False))
    print(bounds,errors)


if __name__=="__main__":
    run()
