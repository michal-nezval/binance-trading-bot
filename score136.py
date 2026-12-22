"""Reprice every accepted print. Account totals and fixed-ticket attribution are separate."""
import json
import numpy as np
from ceiling136 import m,a,ROOT,e,c,RULES,ARMS,BUDGET,inputs,checked
from execution135 import capacity,z,r


def version():
    return dict(c.version(),**{k:m.digest(m.BASE/k) for k in ("plan136.json","prices136.py","ceiling136.py",
         "score136.py","reports/ceiling136/input.json","reports/size135/result.json","reports/size135/audit.json")})


def attribute(days,sc,arm,fetch,books):
    groups={}
    for d in days:
        if d not in books:
            continue
        t=books[d][1][1]
        control=fetch("regular",d,t,BUDGET,sc)
        test=fetch(arm,d,t,BUDGET,sc)
        if not control:
            m.check(not test,"Extra fill")
            continue
        label="missed" if not test else "changed" if abs(test.net-control.net)>1e-8 else "same"
        g=groups.setdefault(label,dict(n=0,winners=0,base=0.,policy=0.,delta=0.))
        g["n"]+=1
        g["winners"]+=int(control.net>0)
        g["base"]+=control.net
        g["policy"]+=test.net if test else 0.
        g["delta"]=g["policy"]-g["base"]
    return groups


def run():
    code=version()
    blocks,books,x,models,arrays=inputs()
    prior=a.ready94.load(c.ROOT/"result.json")["groups"]
    cache={}
    def fetch(arm,d,t,cap,sc):
        book,key=books[d]
        m.check(key[1]==t,"Wrong clock")
        k=arm,d,cap,sc
        if k not in cache:
            rule=RULES[sc]
            cache[k]=checked(book,cap,rule,arm,key,x,models,arrays[d,rule.sale])
        return cache[k]
    groups={}
    errors=[]
    orders=[]
    daily=[]
    count=0
    for w,events in blocks.items():
        groups[w]={}
        for sc in RULES:
            pnl={}
            arms={}
            for arm in ARMS:
                def account(skip=()):
                    return z.replay(events,lambda *args:fetch(arm,*args),BUDGET,sc,skip)
                full=account()
                omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
                runs=dict(standard=full,ex3=account(omit))
                if r.OUTLIER in events:
                    runs["without_oct10"]=account((r.OUTLIER,))
                count+=capacity.verify(events,{(str(BUDGET),sc,tag):acc for tag,acc in runs.items()})
                rec={}
                for tag,acc in runs.items():
                    stats=z.describe(acc)
                    if arm=="regular":
                        old=prior[w][sc]["arms"]["learned"][str(BUDGET)][tag]
                        m.check(all(old[k]==v for k,v in stats.items()),"Changed reference")
                    if arm=="cap" and (stats["net"]<=0 or stats["halt"] or stats["residual"] or
                            (w=="combined" and stats["active_days"]<30)):
                        errors.append("/".join((w,sc,tag)))
                    if arm=="worst" and tag=="standard" and stats["net"]<=0:
                        errors.append(w+"/"+sc+"/worst")
                    rec[tag]=stats
                    fills={day:tx for day,_,_,_,tx in acc.ledger}
                    for day,t,k,_,_,_,cap,filled,net in acc.orders:
                        tx=fills.get(day)
                        book=books[day][0]
                        orders.append((w,sc,arm,tag,day,t,k,cap,filled,net,book.close[t-1],book.close[t+RULES[sc].sale-1],
                            tx.paid if tx else 0.,tx.price if tx else 0.,tx.trigger-t if tx else -1))
                    daily.extend((w,sc,arm,tag,d,v) for d,v in acc.daily.items())
                arms[arm]=rec
                pnl[arm]=np.asarray(list(full.daily.values()))
            bounds=r.perf.bootstrap(pnl["cap"],pnl["regular"])
            bounds["vs_regular"]=bounds.pop("vs_price")
            if w=="combined" and sc=="normal":
                errors.extend(k for k,v in bounds.items() if v["low"]<=0)
            attr={k:attribute(events,sc,k,fetch,books) for k in ARMS if k!="regular"}
            groups[w][sc]=dict(arms=arms,bounds=bounds,attr=attr)
            print(w,sc,[(k,v["standard"]["filled"],round(v["standard"]["net"],2)) for k,v in arms.items()],flush=True)
    m.save_csv(ROOT/"orders.csv","window scenario arm sample day minute asset cap filled net limit arrival paid price age",orders)
    m.save_csv(ROOT/"daily.csv","window scenario arm sample day net",daily)
    m.check(version()==code,"Mixed results")
    info=dict(code=code,groups=groups,checked=count,distinct=len(cache),passed=not errors,errors=errors,
              files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(info,indent=2,allow_nan=False))
    print(count,len(cache),errors)


if __name__=="__main__":
    m.lower_priority()
    run()
