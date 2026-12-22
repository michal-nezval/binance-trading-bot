"""Two independent portfolio replays and a constant-ticket diagnostic on every signal."""
from functools import lru_cache
import json
import numpy as np
import session163 as s
from session163 import m,e,ROOT,WINDOWS,ARMS


def version():
    return dict(s.version(),script163=m.digest(m.BASE/"score163.py"))


def run():
    code=version()
    picks,market=s.read()
    paths={}
    fixed=[]
    @lru_cache(None)
    def fetch(d,k,cap,sc):
        return s.trade(market(d,k),cap,e.RULES[sc])
    for tag in ("standard","ex3"):
        for w in WINDOWS:
            for sc in e.RULES:
                for arm in ARMS:
                    omit=()
                    if tag=="ex3":
                        y=paths[w,sc,arm,"standard"].daily
                        omit=tuple(sorted(y,key=y.get,reverse=True)[:3])
                    paths[w,sc,arm,tag]=e.q.Account(arm,sc,excluded=omit,diagnostics=False)
        for d in WINDOWS["combined"]:
            if tag=="standard" and d in picks:
                for arm in ARMS:
                    names=s.assets(arm,picks[d])
                    for k in names:
                        for sc in e.RULES:
                            tx=fetch(d,k,2000/len(names),sc)
                            fixed.append((d,arm,k,sc,2000/len(names),tx.paid if tx else 0.,
                                          tx.net if tx else 0.,tx.left if tx else 0.))
            for (w,sc,arm,sample),acc in paths.items():
                if tag==sample and d in WINDOWS[w]:
                    s.apply(acc,d,picks,fetch)
            if d.endswith("-01-01"):
                print(tag,d,fetch.cache_info().currsize,flush=True)
    daily=[]
    orders=[]
    groups={}
    errors=[]
    for key,acc in paths.items():
        w,sc,arm,tag=key
        stats=e.z.describe(acc)
        m.check(list(acc.daily)==list(WINDOWS[w]),"Calendar mismatch")
        if arm=="leaders" and (stats["net"]<=0 or stats["halt"] or stats["residual"]):
            errors.append("/".join(key))
        groups.setdefault(w,{}).setdefault(sc,{}).setdefault(arm,{})[tag]=stats
        daily.extend((*key,d,pnl) for d,pnl in acc.daily.items())
        ledger={(d,k):tx for d,_,k,_,tx in acc.ledger}
        for d,t,k,_,_,_,cap,filled,net in acc.orders:
            tx=ledger.get((d,k))
            orders.append((*key,d,k,cap,int(filled),net,tx.paid if tx else 0.,tx.reason if tx else "miss",
                           tx.trigger if tx else -1,tx.last if tx else -1))
    for w,costs in groups.items():
        for sc,res in costs.items():
            first=res["leaders"]["standard"]
            if first["net"]<=res["btc"]["standard"]["net"] or (w=="combined" and first["active_days"]<30):
                errors.append(w+"/"+sc)
            print(w,sc,[(k,round(v["standard"]["net"],2),v["standard"]["active_days"],
                          round(v["ex3"]["net"],2),v["standard"]["halt"]) for k,v in res.items()],flush=True)
    bounds=e.r.perf.bootstrap(*(list(paths["combined","normal",arm,"standard"].daily.values()) for arm in ARMS))
    bounds["vs_btc"]=bounds.pop("vs_price")
    errors.extend(k for k,v in bounds.items() if v["low"]<=0)
    header="window cost arm tag day "
    m.save_csv(ROOT/"daily.csv",header+"net",daily)
    m.save_csv(ROOT/"orders.csv",header+"asset cap filled net paid reason trigger last",orders)
    m.save_csv(ROOT/"fixed.csv","day arm asset cost cap paid net left",fixed)
    m.check(code==version(),"Changed evidence")
    info=dict(code=code,groups=groups,errors=errors,bounds=bounds,
              files={k:m.digest(ROOT/k) for k in ("daily.csv","orders.csv","fixed.csv")})
    m.atomic(ROOT/"result.json",json.dumps(info,indent=2,allow_nan=False))
    print(bounds)


if __name__=="__main__":
    m.lower_priority()
    run()
