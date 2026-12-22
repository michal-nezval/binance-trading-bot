"""Paired accounts with an observed intraday shock switch, full fills and independent cash."""
import json
import numpy as np
import shock153 as h
from shock153 import ARMS,COSTS,TEST,CLOCK,ROOT,LOAD,m,z,e,u,s


def version():
    return dict(h.version(),**{k:m.digest(m.BASE/k) for k in ("score153.py","reports/shock153/input.json")})


def read():
    info=LOAD(ROOT/"input.json")
    m.check(info["code"]==h.version() and info["sha"]==m.digest(ROOT/"triggers.csv"),"Changed schedule")
    events={day:{} for day in TEST}
    for r in z.read(ROOT,"triggers.csv"):
        ev=events[r["day"]]
        level=int(r["bps"])
        m.check(level in h.LEVELS and level not in ev and int(r["minute"]) in CLOCK,"Invalid event")
        ev[level]=int(r["minute"]),m.ASSETS.index(r["asset"])
    return events


def replay(events,adjusted,files,skip=None):
    accounts={(arm,cost):e.q.Account("factored",cost,excluded=() if not skip else skip[arm,cost],diagnostics=False)
              for arm in ARMS for cost in COSTS if cost!="combined_stress" or arm=="gated"}
    for day,raw in zip(TEST,adjusted,strict=True):
        cache={}
        def market(k):
            if k not in cache:
                cache[k]=s.tape.read(day,m.ASSETS[k],files)
            return cache[k]
        for arm in ARMS:
            current=raw.copy()
            current[...,0]=h.signals(arm,raw[...,0],events[day])
            for sc in COSTS:
                if (arm,sc) in accounts:
                    s.day_replay(accounts[arm,sc],day,current,market)
    return accounts


def failures(groups,bounds):
    errors=[]
    normal=groups["normal"]
    if normal["gated"]["full"]["active_days"]<30:
        errors.append("sample")
    for sc,arms in groups.items():
        for key,row in arms["gated"].items():
            if row["net"]<=0 or row["halt"] or row["residual"]:
                errors.append(sc+"/"+key)
    for name,pair in bounds.items():
        if pair["low"]<=0:
            errors.append(name)
    for arm in ("lower","higher"):
        if min(r["net"] for r in normal[arm].values())<=0:
            errors.append(arm)
    return errors


def contrast(full,events):
    primary=full["gated","normal"]
    base=full["original","normal"]
    a,b=({(day,t,asset):tx.net for day,t,asset,_,tx in acc.ledger} for acc in (primary,base))
    prior={key:v for key,v in b.items() if 200 in events[key[0]] and key[1]>=events[key[0]][200][0]}
    matched=a.keys()&prior.keys()
    e.match(sum(prior.values()),LOAD(h.BASE/"context.json")["groups"]["broad2"]["known"]["net"])
    delays={}
    for day,t,asset,cap,tx in primary.ledger:
        lag=tx.buy_first/1e6-events[day][200][0]*60
        m.check(lag>=60,"Purchase before signal")
        delays.setdefault(day,lag)
    by_fold={sp.start:sum(primary.daily[d] for d in u.DAYS[sp.test]) for sp in u.FOLDS}
    return dict(old_conditional=sum(prior.values()),overlap=len(matched),new=len(a.keys()-prior.keys()),
                lost=len(prior.keys()-a.keys()),first_fill_seconds=delays,folds=by_fold)


def run():
    code=version()
    ref=h.evidence()
    events=read()
    _,adjusted=z.adjusted()
    files=s.tape.manifest()
    full=replay(events,adjusted,files)
    skip={k:tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3]) for k,acc in full.items()}
    alt=replay(events,adjusted,files,skip)
    groups={}
    rows=[]
    daily=[]
    for arm,sc in full:
        group=groups.setdefault(sc,{})[arm]={}
        for kind,ledger in (("full",full),("ex3",alt)):
            acc=ledger[arm,sc]
            stats=s.describe(acc)
            stats["omitted"]=list(stats["omitted"])
            group[kind]=stats
            if arm=="original":
                m.check(stats==ref["groups"][sc]["factored"][kind],"Did not reproduce 152")
            rows.extend((sc,arm,kind,d,t,k,cap,int(filled),net) for d,t,k,_,_,_,cap,filled,net in acc.orders)
            daily.extend((sc,arm,kind,*row) for row in acc.daily.items())
        print(arm,sc,group["full"]["active_days"],group["full"]["filled"],round(group["full"]["net"],2),
              round(group["ex3"]["net"],2),flush=True)
    overlap=contrast(full,events)
    bounds={}
    for arm in ("original","mechanical"):
        compare=e.r.perf.bootstrap(*(list(full[k,"normal"].daily.values()) for k in ("gated",arm)))
        bounds["vs_cash"]=compare["vs_cash"]
        bounds["vs_"+arm]=compare["vs_price"]
    m.check(version()==code and files==s.tape.manifest(),"Sources changed")
    m.save_csv(ROOT/"orders.csv","cost arm kind day minute asset budget filled net",rows)
    m.save_csv(ROOT/"daily.csv","cost arm kind day net",daily)
    errors=failures(groups,bounds)
    result=dict(code=code,groups=groups,overlap=overlap,bounds=bounds,
        files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")},errors=errors,passed=not errors)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(bounds,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
