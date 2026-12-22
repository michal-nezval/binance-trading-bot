"""Paired replay and descriptive equal-turnover diagnostic on the frozen calendar."""
import json
import numpy as np
from split137 import ROOT,SIZES,m,a,trade,e,c,inputs,RULES
from execution135 import capacity,z,r


def version():
    return dict(c.version(),**{k:m.digest(m.BASE/k) for k in ("plan137.json","score137.py","split137.py",
         "prices136.py","ceiling136.py","volume136.py","reports/ceiling136/input.json","reports/size135/result.json",
         "reports/size135/audit.json")})


def turnover(events,books,sc,fetch):
    jobs=[books[d] for d in events if d in books]
    def run(arm,cap):
        result=[]
        for book,key in jobs:
            tx=fetch(arm,key[0],key[1],cap,sc)
            result.append((tx.paid,tx.net) if tx else (0.,0.))
        return np.array(result)
    base=run("base",500)
    full=run("full",1000)
    out={}
    for arm in ("split","rising"):
        strategy=run(arm,1000)
        m.check((strategy[:,0]>=base[:,0]-1e-7).all() and (strategy[:,0]<=full[:,0]+1e-7).all(),"Budget comparison")
        paid=strategy[:,0].sum()
        lo,hi=500.,1000.
        for _ in range(60):
            cap=(lo+hi)/2
            if np.minimum(full[:,0],cap).sum()<paid:
                lo=cap
            else:
                hi=cap
        same=run("full",hi)
        m.check(abs(same[:,0].sum()-paid)<1e-6,"Volume mismatch")
        inc=strategy[:,1]-base[:,1]
        added=strategy[:,0]>base[:,0]+1e-7
        m.check(np.max(np.abs(inc[~added]),initial=0.)<1e-6,"Trade changed without fill")
        out[arm]=dict(equivalent=hi,total=float(paid),matched=float(same[:,1].sum()),net=float(strategy[:,1].sum()),
                      advantage=float((strategy[:,1]-same[:,1]).sum()),added=float(paid-base[:,0].sum()),
                      gain=float(inc.sum()),increases=int(added.sum()),better=int((inc>1e-7).sum()),
                      worse=int((inc< -1e-7).sum()))
    return out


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
            cache[k]=trade(book,cap,rule,arm,key,x,models,arrays[d,rule.sale])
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
            for arm,size in SIZES.items():
                def account(skip=()):
                    return z.replay(events,lambda *args:fetch(arm,*args),size,sc,skip)
                full=account()
                omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
                runs=dict(standard=full,ex3=account(omit))
                if r.OUTLIER in events:
                    runs["without_oct10"]=account((r.OUTLIER,))
                count+=capacity.verify(events,{(str(size),sc,tag):acc for tag,acc in runs.items()})
                rec={}
                for tag,acc in runs.items():
                    stats=z.describe(acc)
                    if arm in ("base","full"):
                        old=prior[w][sc]["arms"]["learned"][str(size)][tag]
                        m.check(all(old[k]==v for k,v in stats.items()),"Changed reference")
                    if arm=="split" and (stats["net"]<=0 or stats["halt"] or stats["residual"] or
                            (w=="combined" and stats["active_days"]<30)):
                        errors.append("/".join((w,sc,tag)))
                    rec[tag]=stats
                    fills={day:tx for day,_,_,_,tx in acc.ledger}
                    for day,t,k,_,_,_,cap,filled,net in acc.orders:
                        tx=fills.get(day)
                        orders.append((w,sc,arm,tag,day,t,k,cap,filled,net,
                            tx.paid if tx else 0.,tx.price if tx else 0.,tx.trigger-t if tx else -1))
                    daily.extend((w,sc,arm,tag,d,v) for d,v in acc.daily.items())
                arms[arm]=rec
                pnl[arm]=np.asarray(list(full.daily.values()))
            bounds=r.perf.bootstrap(pnl["split"],pnl["base"])
            bounds["vs_base"]=bounds.pop("vs_price")
            for arm in ("full","rising"):
                bounds["vs_"+arm]=r.perf.bootstrap(pnl["split"],pnl[arm])["vs_price"]
            if w=="combined" and sc=="normal":
                errors.extend(k for k in ("vs_cash","vs_base") if bounds[k]["low"]<=0)
                if bounds["vs_full"]["net"]<0:
                    errors.append("vs_full")
            diag=turnover(events,books,sc,fetch)
            if w!="combined" and sc=="normal" and diag["split"]["advantage"]<=0:
                errors.append(w+"/same_turnover")
            groups[w][sc]=dict(arms=arms,bounds=bounds,turnover=diag)
            print(w,sc,[(k,round(v["standard"]["net"],2)) for k,v in arms.items()],
                  round(diag["split"]["advantage"],2),flush=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    m.save_csv(ROOT/"orders.csv","window scenario arm sample day minute asset cap filled net paid price age",orders)
    m.save_csv(ROOT/"daily.csv","window scenario arm sample day net",daily)
    m.check(version()==code,"Mixed results")
    info=dict(code=code,groups=groups,checked=count,distinct=len(cache),passed=not errors,errors=errors,
              files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(info,indent=2,allow_nan=False))
    print(count,len(cache),errors)


if __name__=="__main__":
    m.lower_priority()
    run()
