"""Paired capacity test on five order budgets. All account paths retain the risk circuit breaker."""
import json
import numpy as np
from execution135 import inputs,checked,ROOT,ARMS,capacity,z,prior,SIZES,RULES,m,a,r

PRIMARY=500


def version():
    return dict(prior.version(),**{k:m.digest(m.BASE/k) for k in ("execution135.py","scale135.py","plan135.json",
              "size111.py","capacity111.py","plan111.json","execution108.py","reports/size111/result.json",
              "reports/paths134/result.json","reports/paths134/audit.json")})


def evidence():
    ref=a.ready94.load(z.ROOT/"result.json")
    dynamic=a.ready94.load(prior.ROOT/"result.json")
    m.check(ref["inputs"]==capacity.version() and dynamic["code"]==prior.version() and
            a.ready94.load(prior.ROOT/"audit.json")["source"]==m.digest(prior.ROOT/"result.json")
            and tuple(SIZES)==(125,250,500,1000,2000),"Unverified source")
    return ref["groups"],dynamic["periods"]


def compare(stats,base):
    for k,v in base.items():
        if k not in ("scaled_125","early"):
            m.check(stats[k]==v,"Different "+k)
    if "early" in base:
        m.check(stats["early"]==base["early"],"Different sale count")


def compute(blocks,books,x,models):
    groups={}
    cache={}
    controls,forecast=evidence()
    count=0
    orders=[]
    daily=[]
    for w,events in blocks.items():
        results={sc:{} for sc in RULES}
        accounts={}
        for arm in ARMS:
            def fetch(day,at,cap,sc):
                book,key=books[day]
                m.check(at==key[1],"Changed signal")
                k=arm,day,cap,sc
                if k not in cache:
                    cache[k]=checked(book,cap,RULES[sc],arm,key,x,models)
                return cache[k]
            runs=z.runs(events,fetch)
            count+=capacity.verify(events,runs)
            for (size,sc,tag),acc in runs.items():
                key=(w,arm,size,sc,tag)
                stats=z.describe(acc)
                stats["early"]=sum(tx.reason in ("learned","ten") for *_,tx in acc.ledger)
                if arm=="hour":
                    compare(stats,controls[w][sc]["arms"][size][tag])
                if arm=="learned" and size=="125" and sc in prior.SC:
                    compare(stats,forecast[w]["scenarios"][sc]["arms"]["broad3_learned"][tag])
                results[sc].setdefault(arm,{}).setdefault(size,{})[tag]=stats
                if tag=="standard":
                    accounts[arm,int(size),sc]=np.array(list(acc.daily.values()))
                fills={d:t for d,_,_,_,t in acc.ledger}
                for day,at,asset,_,_,_,cap,filled,net in acc.orders:
                    tx=fills.get(day)
                    details=(tx.paid,tx.price,tx.qty,tx.trigger-at,tx.reason,tx.last,tx.left,tx.gross,tx.fees,tx.slip
                             ) if tx else (0.,0.,0.,-1,"miss",-1,0.,0.,0.,0.)
                    orders.append((*key,day,at,asset,cap,filled,net,*details))
                daily.extend((*key,day,net) for day,net in acc.daily.items())
        groups[w]={}
        for sc,res in results.items():
            series=accounts["learned",PRIMARY,sc]
            bounds=r.perf.bootstrap(series,accounts["learned",125,sc])
            bounds["vs_125"]=bounds.pop("vs_price")
            for arm in ("hour","ten"):
                bounds["vs_"+arm]=r.perf.bootstrap(series,accounts[arm,PRIMARY,sc])["vs_price"]
            groups[w][sc]=dict(arms=res,bounds=bounds)
            print(w,sc,[[round(res[arm][str(size)]["standard"]["net"],2) for size in SIZES] for arm in ARMS],flush=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    m.save_csv(ROOT/"orders.csv","window arm size scenario sample day minute asset cap filled net paid price qty age reason last left gross fees slip",orders)
    m.save_csv(ROOT/"daily.csv","window arm size scenario sample day net",daily)
    return groups,count,len(cache)


def fail(groups):
    errors=[]
    for w,group in groups.items():
        for sc,res in group.items():
            for tag,stats in res["arms"]["learned"][str(PRIMARY)].items():
                if stats["halt"] or stats["residual"] or stats["net"]<=0 or (w=="combined" and stats["active_days"]<30):
                    errors.append("/".join((w,sc,tag)))
    for k,v in groups["combined"]["normal"]["bounds"].items():
        if v["low"]<=0:
            errors.append(k)
    return errors


def run():
    code=version()
    groups,count,distinct=compute(*inputs())
    errors=fail(groups)
    m.check(version()==code,"Changed files")
    report=dict(code=code,groups=groups,checked=count,distinct=distinct,passed=not errors,errors=errors,
                files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))
    print(count,distinct,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
