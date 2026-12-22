"""Evaluate separately trained sellers on fast, slow and earliest clocks."""
from functools import lru_cache
import csv
import json
import numpy as np
import fills141 as simulator
import old122
import signals143 as s
from signals143 import m,e,p,f,ROOT,LOAD,WINDOWS

ARMS={f"{kind}_{name}":(kind,name) for kind in ("fast","slow","either") for name in ("learned","hour","ten")}
PRIMARY="either_learned"


def version():
    return dict(s.version(),**{k:m.digest(m.BASE/k) for k in ("archives143.py","score143.py","fills141.py",
        "execution135.py","size111.py","capacity111.py","old122.py","performance95.py","reports/hour143/fit.json",
        "reports/hour143/signals.json","reports/hour143/archives.json")})


def prepare():
    events,x=s.read()
    fit=LOAD(ROOT/"fit.json")
    m.check(fit["code"]==f.version() and all(m.digest(ROOT/k)==v for k,v in fit["files"].items()),
            "Changed training")
    info=LOAD(ROOT/"archives.json")
    m.check(info["code"]==m.digest(m.BASE/"archives143.py") and info["source"]==m.digest(ROOT/"signals.json")
            and info["sha"]==m.digest(ROOT/"archives.csv"),"Changed archive")
    with (ROOT/"archives.csv").open(newline="") as src:
        rows={(r["day"],r["asset"]):r for r in csv.DictReader(src)}
    m.check(list(rows)==s.requests(events) and len(rows)==info["files"],"Missing days")
    models=dict(slow=fit["models"],fast=LOAD(p.ROOT/"fit.json")["models"])
    prior=e.prior.r.f
    early=prior.manifest()
    files=e.r.tape.manifest()
    hashes=LOAD(f.FILES)["archives"]
    books={}
    for d,g in events.items():
        for t,k in g.values():
            if (d,k) in books:
                continue
            if d in WINDOWS["old_usdc"]:
                path=prior.path(d,k)
                row=rows[d,k]
                if path.name in early:
                    m.check(row["digest"]==early[path.name][0],"Changed old market")
                    book=prior.tape.read(path,d,k,early[path.name])
                else:
                    _,book=old122.load(row,hashes)
            else:
                book=e.r.tape.read(d,k,files)
            books[d,k]=book
    total=sum(len(b.buy.times)+len(b.sell.times) for b in books.values())
    @lru_cache(None)
    def fetch(d,origin,cap,sc,name):
        t,k=events[d][origin]
        return simulator.checked(books[d,k],cap,e.RULES[sc],name,(d,t,k),x[origin],models[origin])
    return events,fetch,total


def calendar(events,days,kind):
    signals={}
    origins={}
    for day in days:
        g=events.get(day,{})
        source=s.choose(g.get("fast"),g.get("slow")) if kind=="either" else kind
        if source in g:
            t,k=g[source]
            signals[day]=dict(signal=dict(immediate=t,asset=k))
            origins[day]=source
        else:
            signals[day]=dict(signal=None)
    return signals,origins


def simulate(events,days,arm,sc,fetch):
    kind,name=ARMS[arm]
    signals,origins=calendar(events,days,kind)
    def trade(d,t,cap,scenario):
        m.check(t==events[d][origins[d]][0],"Entry clock")
        return fetch(d,origins[d],cap,scenario,name)
    full=e.z.replay(signals,trade,500,sc)
    omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
    runs=dict(standard=full,ex3=e.z.replay(signals,trade,500,sc,omit))
    count=e.capacity.verify(signals,{("500",sc,tag):acc for tag,acc in runs.items()})
    return runs,count,origins


def effects(days,events,pnl):
    groups={k:[] for k in ("new","replaced","kept")}
    for d,net,before in zip(days,pnl[PRIMARY],pnl["fast_learned"],strict=True):
        if d not in events:
            continue
        g=events[d]
        label="new" if "fast" not in g else "replaced" if s.choose(g["fast"],g.get("slow"))=="slow" else "kept"
        groups[label].append(net-before)
    return {k:dict(days=len(v),gain=float(sum(v))) for k,v in groups.items()}


def run():
    code=version()
    events,fetch,prints=prepare()
    baseline=LOAD(e.ROOT/"result.json")["groups"]
    m.check(LOAD(e.ROOT/"audit.json")["source"]==m.digest(e.ROOT/"result.json"),"Invalid baseline")
    output={}
    orders=[]
    daily=[]
    failures=[]
    checked=0
    for win,days in WINDOWS.items():
        scenarios=output[win]={}
        for sc in e.RULES:
            arms={}
            pnl={}
            for arm,(kind,name) in ARMS.items():
                scores=arms[arm]={}
                runs,n,origins=simulate(events,days,arm,sc,fetch)
                checked+=n
                for tag,acc in runs.items():
                    stats=scores[tag]=e.z.describe(acc)
                    if kind=="fast":
                        ref=baseline[win][sc]["arms"][name]["500"][tag]
                        m.check(all(ref[k]==v for k,v in stats.items()),"Different fast controls")
                    stats["new_fills"]=sum("fast" not in events[d] for d,*_ in acc.ledger)
                    orders.extend((win,sc,arm,tag,d,origins[d],t,k,cap,int(filled),net) for
                                  d,t,k,_,_,_,cap,filled,net in acc.orders)
                    daily.extend((win,sc,arm,tag,d,v) for d,v in acc.daily.items())
                pnl[arm]=np.asarray(list(runs["standard"].daily.values()))
            for tag in ("standard","ex3"):
                fast,slow,both=(arms[n+"_learned"][tag] for n in ("fast","slow","either"))
                if slow["net"]<=0 or both["net"]<=fast["net"] or any(
                        a["halt"] or a["residual"] for a in (both,slow)):
                    failures.append("/".join((win,sc,tag)))
            bounds={k:e.r.perf.bootstrap(pnl[PRIMARY],pnl[k])["vs_price"]
                    for k in ("fast_learned","either_ten","either_hour")}
            if win=="combined" and sc=="normal":
                if arms[PRIMARY]["standard"]["new_fills"]<30:
                    failures.append("new_fills")
                failures.extend(k for k,v in bounds.items() if v["low"]<=0)
            scenarios[sc]=dict(arms=arms,bounds=bounds,effects=effects(days,events,pnl))
            print(win,sc,[round(v["standard"]["net"],2) for v in arms.values()],flush=True)
    m.save_csv(ROOT/"daily.csv","window scenario arm tag day net",daily)
    m.save_csv(ROOT/"orders.csv","window scenario arm tag day origin minute asset cap filled net",orders)
    m.check(code==version(),"Changed evidence")
    result=dict(code=code,groups=output,checked=checked,prints=prints,distinct=fetch.cache_info().currsize,
                passed=not failures,failures=failures,files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(checked,failures)


if __name__=="__main__":
    m.lower_priority()
    run()
