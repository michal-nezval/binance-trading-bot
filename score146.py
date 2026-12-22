"""One-attempt controls plus uncensored comparisons at constant capital per proposal."""
from functools import lru_cache
import json
import numpy as np
import absorb146 as h
import fills141 as sim
from absorb146 import ROOT,WINDOWS,ARMS,m,e,a


def version():
    return dict(h.version(),**{k:m.digest(m.BASE/k) for k in ("score146.py","reports/absorb146/signals.json")})


def prepare(events):
    files=e.r.tape.manifest()
    books={}
    for d,g in events.items():
        for k in sorted({k for t,k in g.values()}):
            books[d,k]=e.r.tape.read(d,m.ASSETS[k],files)
    @lru_cache(None)
    def fetch(d,t,k,cap,sc,name):
        return sim.checked(books[d,k],cap,e.RULES[sc],name,(d,t,m.ASSETS[k]),{},None)
    return fetch,sum(len(b.buy.times)+len(b.sell.times) for b in books.values())


def simulate(days,events,arm,sc,fetch):
    policy="ten" if arm=="ten" else "hour"
    signals={}
    for d in days:
        v=events[d].get(arm)
        signals[d]=dict(signal=dict(immediate=v[0],asset=m.ASSETS[v[1]]) if v else None)
    def execute(d,t,cap,scenario):
        return fetch(d,t,events[d][arm][1],cap,scenario,policy)
    def replay(omit=()):
        return e.z.replay(signals,execute,500,sc,omit)
    full=replay()
    omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
    runs=dict(standard=full,ex3=replay(omit))
    checked=e.capacity.verify(signals,{("500",sc,tag):acc for tag,acc in runs.items()})
    return runs,checked


def diagnostics(events,fetch):
    rows=[]
    for d,g in events.items():
        if "base" not in g:
            continue
        t,k=g["base"]
        branch="confirmed" if "confirmed" in g else "rejected" if "known" in g else "missing"
        for sc in e.RULES:
            tx=fetch(d,t,k,500,sc,"hour")
            vals=(tx.paid,tx.gross,tx.fees,tx.slip,tx.net,tx.left) if tx else (0.,)*6
            rows.append((d,t,m.ASSETS[k],branch,sc,int("shock" in g),*vals))
    m.save_csv(ROOT/"fixed.csv","day minute asset group scenario shock paid gross fees slip net left",rows)


def run():
    code=version()
    m.check(a.ready94.load(e.ROOT/"audit.json")["source"]==m.digest(e.ROOT/"result.json"),"Invalid controls")
    reference=a.ready94.load(e.ROOT/"result.json")["groups"]["prints"]
    events=h.read()
    fetch,prints=prepare(events)
    diagnostics(events,fetch)
    groups={}
    daily=[]
    orders=[]
    failures=[]
    checked=0
    for win,days in WINDOWS.items():
        groups[win]={}
        for sc in e.RULES:
            arms={}
            pnl={}
            for arm in ARMS:
                scores=arms[arm]={}
                runs,n=simulate(days,events,arm,sc,fetch)
                checked+=n
                for tag,acc in runs.items():
                    stats=scores[tag]=e.z.describe(acc)
                    if win=="combined" and arm=="shock":
                        ref=reference[sc]["arms"]["hour"]["500"][tag]
                        m.check(all(ref[k]==v for k,v in stats.items()),"Changed baseline")
                    stats["new_fills"]=sum("shock" not in events[d] for d,*_ in acc.ledger)
                    daily.extend((win,sc,arm,tag,d,net) for d,net in acc.daily.items())
                    orders.extend((win,sc,arm,tag,d,t,k,cap,int(filled),net) for d,t,k,_,_,_,cap,filled,net in acc.orders)
                pnl[arm]=np.asarray(list(runs["standard"].daily.values()))
            bounds={}
            for name in ("known","btc"):
                pair=e.r.perf.bootstrap(pnl["confirmed"],pnl[name])
                bounds["vs_cash"]=pair["vs_cash"]
                bounds["vs_"+name]=pair["vs_price"]
            bounds["increment"]=e.r.perf.bootstrap(pnl["either"],pnl["shock"])["vs_price"]
            if win=="combined" and sc=="normal":
                if arms["confirmed"]["standard"]["new_fills"]<30:
                    failures.append("new_days")
                failures.extend(k for k,v in bounds.items() if v["low"]<=0)
            for tag in ("standard","ex3"):
                c,j,b=(arms[k][tag] for k in ("confirmed","either","shock"))
                if c["net"]<=0 or j["net"]<=b["net"] or any(a0["halt"] or a0["residual"] for a0 in (c,j)):
                    failures.append("/".join((win,sc,tag)))
            groups[win][sc]=dict(arms=arms,bounds=bounds)
            print(win,sc,[round(arms[k]["standard"]["net"],2) for k in ARMS],flush=True)
    m.save_csv(ROOT/"daily.csv","window scenario arm tag day net",daily)
    m.save_csv(ROOT/"orders.csv","window scenario arm tag day minute asset cap filled net",orders)
    m.check(version()==code,"Sources changed")
    result=dict(code=code,groups=groups,checked=checked,prints=prints,distinct=fetch.cache_info().currsize,
                passed=not failures,failures=failures,files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv","fixed.csv")})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(checked,failures)


if __name__=="__main__":
    m.lower_priority()
    run()
