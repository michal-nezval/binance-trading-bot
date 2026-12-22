"""Historical wave and crash controls with matching entry and exit costs."""
import json
import numpy as np
import extended138 as h
import tape138 as tapes
from extended138 import WINDOWS,ROOT,ARMS,m,a
from execution135 import capacity,z,r,RULES,match


def version():
    return dict(tapes.version(),**{k:m.digest(m.BASE/k) for k in ("score138.py","reports/extended138/tapes.json",
        "execution135.py","size111.py","capacity111.py","execution108.py","check108.py","plan111.json",
        "rebound103.py","performance95.py","tape100.py","tape95.py")})


def markets(events):
    early=tapes.manifest()
    files=r.tape.manifest()
    books={}
    for d,group in events.items():
        for k in sorted({k for t,k in group.values()}):
            asset=m.ASSETS[k]
            if d in h.OLD:
                file=tapes.path(d,asset)
                book=tapes.tape.read(file,d,asset,early[file.name])
            else:
                book=r.tape.read(d,asset,files)
            books[d,k]=book
    return books


def diagnostics(days,events,fetch):
    groups={"shared":[],"separate":[]}
    rows=[]
    for d in days:
        if "reclaim" not in events[d]:
            continue
        def value(arm):
            t,k=events[d][arm]
            tx=fetch(d,t,k,125,"normal")
            return tx.net if tx else 0.
        row=tuple(value(k) for k in ("reclaim","pullback","immediate","btc"))
        groups["shared" if "shock" in events[d] else "separate"].append(row)
        rows.append((d,*row,int("shock" in events[d])))
    out={}
    for name,group in dict(**groups,all=groups["shared"]+groups["separate"]).items():
        totals=np.array(group).reshape(-1,4).sum(0)
        out[name]=dict(n=len(group),**dict(zip(("reclaim","pullback","immediate","btc"),totals.tolist())))
    return out,rows


def run():
    code=version()
    events=h.read()
    books=markets(events)
    prior=a.ready94.load(z.ROOT/"result.json")
    m.check(prior["inputs"]==capacity.version(),"Invalid 111 comparison")
    cache={}
    def fetch(d,t,k,cap,sc):
        key=d,t,k,cap,sc
        if key not in cache:
            cache[key]=z.checked(books[d,k],t,cap,RULES[sc])
        return cache[key]
    results={}
    orders=[]
    daily=[]
    errors=[]
    count=0
    for w,days in WINDOWS.items():
        diag,rows=diagnostics(days,events,fetch)
        if w=="combined" and diag["separate"]["n"]<30:
            errors.append("independent_days")
        if w=="extended":
            m.save_csv(ROOT/"pairs.csv","day reclaim pullback immediate btc shared",rows)
        scenarios={}
        for sc in RULES:
            pnl={}
            arms={}
            for arm in ARMS:
                signals={}
                for d in days:
                    v=events[d].get(arm)
                    signals[d]=dict(signal=dict(immediate=v[0],asset=m.ASSETS[v[1]]) if v else None)
                def account(skip=()):
                    return z.replay(signals,lambda d,t,cap,scenario:fetch(d,t,events[d][arm][1],cap,scenario),125,sc,skip)
                full=account()
                omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
                runs=dict(standard=full,ex3=account(omit))
                if r.OUTLIER in days:
                    runs["without_oct10"]=account((r.OUTLIER,))
                count+=capacity.verify(signals,{("125",sc,tag):acc for tag,acc in runs.items()})
                rec={}
                for tag,acc in runs.items():
                    stats=z.describe(acc)
                    if arm=="shock" and w in ("combined","extended","older"):
                        before={"combined":"prints","extended":"combined","older":"old_usdc"}[w]
                        old=prior["groups"][before][sc]["arms"]["125"][tag]
                        m.check(all(old[k]==v for k,v in stats.items()),"Changed reference")
                    if arm=="reclaim" and w in h.w.WINDOWS and (stats["net"]<=0 or stats["halt"] or stats["residual"]):
                        errors.append("/".join((w,sc,tag)))
                    rec[tag]=stats
                    orders.extend((w,sc,arm,tag,d,t,k,cap,filled,net) for d,t,k,_,_,_,cap,filled,net in acc.orders)
                    daily.extend((w,sc,arm,tag,d,v) for d,v in acc.daily.items())
                arms[arm]=rec
                pnl[arm]=np.asarray(list(full.daily.values()))
            if w=="combined" and sc=="normal" and sum(t[8] and "shock" not in events[t[4]]
                    for t in orders if t[:4]==(w,sc,"reclaim","standard"))<30:
                errors.append("independent_fills")
            bounds=r.perf.bootstrap(pnl["reclaim"],pnl["immediate"])
            bounds["vs_immediate"]=bounds.pop("vs_price")
            bounds["vs_pullback"]=r.perf.bootstrap(pnl["reclaim"],pnl["pullback"])["vs_price"]
            bounds["either_vs_shock"]=r.perf.bootstrap(pnl["either"],pnl["shock"])["vs_price"]
            if w=="combined" and sc=="normal":
                errors.extend(k for k,v in bounds.items() if v["low"]<=0)
            scenarios[sc]=dict(arms=arms,bounds=bounds)
            print(w,sc,[round(sum(v),2) for v in pnl.values()],flush=True)
        results[w]=dict(diag=diag,scenarios=scenarios)
    m.save_csv(ROOT/"orders.csv","window scenario arm sample day minute asset cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","window scenario arm sample day net",daily)
    m.check(version()==code,"Mixed results")
    info=dict(code=code,periods=results,checked=count,distinct=len(cache),passed=not errors,errors=errors,
              files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv","pairs.csv")})
    m.atomic(ROOT/"result.json",json.dumps(info,indent=2,allow_nan=False))
    print(count,len(cache))


if __name__=="__main__":
    m.lower_priority()
    run()
