"""Replay the first accepted entry, separately accounting for displaced later proposals."""
from functools import lru_cache
import json
import screen161 as g
from screen161 import e,m,ROOT,LOAD,prev

ARMS=("base","always2","only2","sequence")


def choose(group,arm):
    m.check(arm in ARMS,"Bad policy")
    first=group["broad2"]
    if arm=="always2" or (arm!="base" and first["take"]):
        return first
    if arm=="only2":
        return None
    deep=group.get("broad3")
    return deep if deep and deep["take"] else None


def version():
    return dict(g.version(),script=m.digest(m.BASE/"score161.py"),signals161=m.digest(ROOT/"signals.json"))


def run():
    code=version()
    data=LOAD(ROOT/"signals.json")
    m.check(g.version()==data["code"] and g.tail.read()[0]==data["extra"],"Signal drift")
    days=data["days"]
    reference=LOAD(prev.ROOT/"result.json")
    m.check(reference["code"]==prev.version() and LOAD(prev.ROOT/"audit.json")["source"]==m.digest(prev.ROOT/"result.json"),
            "Unverified control")
    schedule,x,models,early,files=e.prior.r.inputs()
    books={}
    for d,group in days.items():
        for arm,sig in group.items():
            t,k=schedule[d][arm]
            asset=m.ASSETS[k]
            m.check((t,asset)==(sig["immediate"],sig["asset"]) and sig["take"]==(sig["value"]>0),"Wrong clock")
            if (d,asset) in books:
                continue
            if d in e.prior.WINDOWS["old_usdc"]:
                f=e.prior.r.f
                path=f.path(d,asset)
                book=f.tape.read(path,d,asset,early[path.name])
            else:
                book=e.r.tape.read(d,asset,files)
            books[d,asset]=book
    @lru_cache(None)
    def trade(d,t,k,cap,sc):
        return e.checked(books[d,k],cap,e.RULES[sc],"learned",(d,t,k),x,models)
    daily=[]
    orders=[]
    groups={}
    errors=[]
    count=0
    for w,period in e.prior.WINDOWS.items():
        costs=groups[w]={}
        for sc in e.RULES:
            res=costs[sc]={}
            paths={}
            for arm in ARMS:
                events={d:dict(signal=choose(days[d],arm) if d in days else None) for d in period}
                def fetch(d,t,cap,cost):
                    return trade(d,t,events[d]["signal"]["asset"],cap,cost)
                full=e.z.replay(events,fetch,2000,sc)
                omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
                alt=e.z.replay(events,fetch,2000,sc,omit)
                count+=e.capacity.verify(events,{("2000",sc,"standard"):full,("2000",sc,"ex3"):alt})
                paths[arm]=full.daily
                results=res[arm]={}
                for tag,acc in (("standard",full),("ex3",alt)):
                    stats=results[tag]=e.z.describe(acc)
                    if arm=="base":
                        m.check(stats==reference["groups"][w][sc]["2000"]["regime"][tag],"Control mismatch")
                    daily.extend((w,sc,arm,tag,d,v) for d,v in acc.daily.items())
                    orders.extend((w,sc,arm,tag,d,t,k,cap,int(filled),v) for d,t,k,_,_,_,cap,filled,v in acc.orders)
            main=res["sequence"]["standard"]
            control=res["base"]["standard"]
            if (main["net"]<=control["net"] or main["drawdown_pct"]>control["drawdown_pct"] or
                main["filled"]<=control["filled"] or any(v["halt"] or v["residual"] or v["net"]<=0
                                                        for v in res["sequence"].values())):
                errors.append(w+"/"+sc)
            if (w,sc)==("combined","normal"):
                bounds=e.r.perf.bootstrap(list(paths["sequence"].values()),list(paths["base"].values()))
                bounds["vs_base"]=bounds.pop("vs_price")
                errors.extend(k for k,v in bounds.items() if v["low"]<=0)
            if w=="combined":
                print(sc,[(k,v["standard"]["filled"],round(v["standard"]["net"],2),round(v["ex3"]["net"],2),
                           v["standard"]["halt"]) for k,v in res.items()],flush=True)
    m.check(code==version(),"Version drift")
    header="window cost arm tag day "
    m.save_csv(ROOT/"daily.csv",header+"net",daily)
    m.save_csv(ROOT/"orders.csv",header+"minute asset cap filled net",orders)
    files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")}
    info=dict(code=code,groups=groups,bounds=bounds,errors=errors,checked=count,files=files)
    m.atomic(ROOT/"result.json",json.dumps(info,indent=2,allow_nan=False))
    print(bounds,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
