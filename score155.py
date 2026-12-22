"""Paired long-only one-hour replays. Compare realized returns and sources of convergence."""
import json
from functools import lru_cache
import numpy as np
import peer155 as p
from peer155 import e,q,ROOT,m,TEST,ARMS,LOAD

COSTS=q.COSTS


def version():
    return dict(p.version(),**{k:m.digest(m.BASE/k) for k in ("score155.py","reports/peer155/input.json")})


def read():
    info=LOAD(ROOT/"input.json")
    m.check(info["code"]==p.version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),
            "Changed event panel")
    pairs={(r["day"],r["asset"]):r for r in q.z.read(ROOT,"peers.csv")}
    signals={r["day"]:r for r in q.z.read(ROOT,"signals.csv")}
    m.check(len(pairs)==info["pairs"] and len(signals)==info["signals"],"Duplicate events")
    return pairs,signals


def roles(row,arm):
    return "BTC" if arm=="btc" else row[arm]


def evaluate(events,arm,sc,execute):
    calendar={day:dict(signal=None) for day in TEST}
    for day,row in events.items():
        calendar[day]["signal"]=dict(immediate=int(row["minute"]),asset=roles(row,arm))
    def trade(day,t,budget,cost):
        return execute(day,t,roles(events[day],arm),budget,cost)
    acc=e.z.replay(calendar,trade,500,sc)
    omit=tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3])
    ex=e.z.replay(calendar,trade,500,sc,omit)
    checked=e.capacity.verify(calendar,{("500",sc,"standard"):acc,("500",sc,"ex3"):ex})
    return acc,ex,checked


def movement(market,t):
    def active(j):
        return any(side.boundaries[j]>side.boundaries[j-5] for side in (market.buy,market.sell))
    if active(t) and active(t+60):
        return float(np.log(market.close[t+59]/market.close[t-1]))


def diagnostics(signals,pairs,books,execute,shock):
    rows=[]
    matched=[]
    for day,row in signals.items():
        lag,peer=row["lag"],row["peer"]
        t=int(row["minute"])
        moves=[movement(books[day,k],t) for k in (lag,peer)]
        alpha,beta=(float(pairs[day,lag][k]) for k in ("alpha","beta"))
        close=None if None in moves else moves[0]-beta*moves[1]
        a,b=[execute(day,t,k,500,"normal") for k in (lag,peer)]
        if a and b:
            size=min(a.paid,b.paid)
            matched.append([size,size*a.net/a.paid,size*b.net/b.paid])
        rows.append((day,t,lag,peer,int(200 not in shock[day]),*moves,close,alpha,beta,
                     a.net if a else None,b.net if b else None))
    m.save_csv(ROOT/"moves.csv","day minute lag peer outside lag_move peer_move convergence alpha beta lag_net peer_net",rows)
    valid=[r for r in rows if r[7] is not None]
    narrowed=[r for r in valid if r[7]>0]
    size,a,b=np.sum(matched,axis=0) if matched else (0.,0.,0.)
    return dict(active=len(valid),closed=len(narrowed),lag_up=sum(r[5]>0 for r in narrowed),
                lag_flat_or_down=sum(r[5]<=0 for r in narrowed),peer_down=sum(r[6]<0 for r in narrowed),
                matched=len(matched),capital=float(size),lag_net=float(a),peer_net=float(b))


def run():
    code=version()
    pairs,signals=read()
    shock=q.read()
    files=e.r.tape.manifest()
    books={(day,k):e.r.tape.read(day,k,files) for day,row in signals.items()
           for k in set(roles(row,arm) for arm in ARMS)}
    @lru_cache(None)
    def execute(day,t,asset,budget,cost):
        return q.s.audit.checked(books[day,asset],budget,e.RULES[cost],"hour",(day,t,asset),{},None)
    diag=diagnostics(signals,pairs,books,execute,shock)
    print(diag)
    groups={}
    daily=[]
    orders=[]
    errors=[]
    count=0
    for sc in COSTS:
        results=groups[sc]={}
        full={}
        for arm in ARMS:
            acc,alt,n=evaluate(signals,arm,sc,execute)
            full[arm]=acc
            count+=n
            result=results[arm]={}
            for key,ledger in (("full",acc),("ex3",alt)):
                stats=result[key]=q.s.describe(ledger)
                outside=[day for day,*_ in ledger.ledger if 200 not in shock[day]]
                stats["outside"]=len(outside)
                stats["outside_net"]=sum(ledger.daily[d] for d in outside)
                if arm=="lag" and (stats["net"]<=0 or stats["halt"] or stats["residual"]):
                    errors.append(sc+"/"+key)
                daily.extend((sc,arm,key,d,v) for d,v in ledger.daily.items())
                orders.extend((sc,arm,key,d,t,k,cap,int(filled),net) for d,t,k,_,_,_,cap,filled,net in ledger.orders)
            print(sc,arm,acc.summary()["filled"],round(result["full"]["net"],2),round(result["ex3"]["net"],2),
                  round(result["full"]["outside_net"],2),flush=True)
        if sc=="normal":
            bounds=e.r.perf.bootstrap(*(list(full[k].daily.values()) for k in ("lag","peer")))
            bounds["vs_peer"]=bounds.pop("vs_price")
            errors.extend(k for k,v in bounds.items() if v["low"]<=0)
            if results["lag"]["full"]["outside"]<30:
                errors.append("sample")
            if results["lag"]["full"]["outside_net"]<=0:
                errors.append("outside")
    m.check(code==version() and files==e.r.tape.manifest(),"Sources changed")
    m.save_csv(ROOT/"orders.csv","cost arm kind day minute asset budget filled net",orders)
    m.save_csv(ROOT/"daily.csv","cost arm kind day net",daily)
    result=dict(code=code,groups=groups,diagnostic=diag,bounds=bounds,checked=count,files={
        k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv","moves.csv")},errors=errors,passed=not errors)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(bounds,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
