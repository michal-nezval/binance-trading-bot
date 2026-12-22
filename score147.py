"""Paired latency sensitivity. Day, not timing simulation, remains the unit of evidence."""
from functools import lru_cache
import json
import numpy as np
import delay147 as d
from delay147 import e,m,ROOT,LAGS,ARMS,MODES
LOAD=e.a.ready94.load
COSTS=("normal","thin")


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan147.json","score147.py","delay147.py","execution135.py",
        "fills141.py","size111.py","capacity111.py","liquidate134.py","performance95.py","account95.py",
        "reports/size135/result.json","reports/size135/audit.json","reports/paths134/fit.json")}


def describe(values):
    v=np.asarray(values,dtype=float)
    m.check(len(v)==len(LAGS) and np.isfinite(v).all(),"Missing delay path")
    return dict(mean=float(v.mean()),median=float(np.median(v)),positive=int((v>0).sum()),
                p05=float(np.quantile(v,.05)),p95=float(np.quantile(v,.95)),low=float(v.min()),high=float(v.max()))


def check_reference(acc,ref):
    stats=acc.summary()
    for k,v in stats.items():
        if isinstance(v,float):
            e.match(v,ref[k])
        else:
            m.check(v==ref[k],"Mismatch "+k)


def series(mode,sc,label,blocks,fetch,ref):
    size,name=ARMS[label]
    accounts={w:[] for w in blocks}
    count=0
    references=0
    for i,lag in enumerate(LAGS):
        def trade(day,t,budget,scenario):
            return fetch(day,t,budget,scenario,name,mode,i)
        for w,events in blocks.items():
            main=e.z.replay(events,trade,size,sc)
            skip=tuple(sorted(main.daily,key=main.daily.get,reverse=True)[:3])
            other=e.z.replay(events,trade,size,sc,skip)
            checked={(str(size),sc,"standard"):main,(str(size),sc,"ex3"):other}
            count+=e.capacity.verify(events,checked)
            if mode=="fixed" and lag in (60,180):
                rate=sc if lag==60 else ("late" if sc=="normal" else "combined_stress")
                controls=ref[w][rate]["arms"][name][str(size)]
                check_reference(main,controls["standard"])
                check_reference(other,controls["ex3"])
                references+=2
            accounts[w].append((main,other))
    return accounts,count,references


def run():
    code=version()
    m.check(LOAD(e.ROOT/"audit.json")["source"]==m.digest(e.ROOT/"result.json"),"Invalid account")
    ref=LOAD(e.ROOT/"result.json")["groups"]
    blocks,books,x,models=e.inputs()
    schedule=d.clocks(books)
    @lru_cache(None)
    def execute(day,cap,sc,name,latency):
        book,key=books[day]
        return d.checked(book,key,cap,e.RULES[sc],name,x,models,latency)
    def fetch(day,t,cap,sc,name,mode,i):
        m.check(books[day][1][1]==t,"Changed signal")
        return execute(day,cap,sc,name,d.delays(mode,i,schedule[day]))
    ROOT.mkdir(exist_ok=True,parents=True)
    records=[]
    contributions=[]
    total=references=0
    groups={}
    errors=[]
    for mode in MODES:
        groups[mode]={}
        for sc in COSTS:
            result=groups[mode][sc]={}
            primary={}
            for label in (ARMS if mode in ("paired","fixed") else ("model",)):
                group=result[label]={}
                windows,n,nref=series(mode,sc,label,blocks,fetch,ref)
                total+=n
                references+=nref
                for w,paths in windows.items():
                    net=[]
                    ex=[]
                    dd=[]
                    risk=[]
                    halts=0
                    rows=[]
                    for i,(acc,alt) in enumerate(paths):
                        value=acc.cash-e.q.INITIAL
                        omitted=alt.cash-e.q.INITIAL
                        count=sum(t.reason=="risk" for *_,t in acc.ledger)
                        records.append((mode,sc,label,w,i,value,omitted,100*acc.drawdown,len(acc.ledger),count,
                                        acc.halt,alt.halt))
                        net.append(value)
                        ex.append(omitted)
                        dd.append(acc.drawdown*100)
                        risk.append(count)
                        halts+=int(bool(acc.halt or alt.halt))
                        rows.append(list(acc.daily.values()))
                    stats=group[w]=dict(net=describe(net),ex3=describe(ex),drawdown=describe(dd),
                                        risk=describe(risk),halts=halts)
                    daily=np.asarray(rows)
                    if label=="model":
                        primary[w]=daily
                        if mode in ("paired","fixed") and (halts or min(stats[k]["p05"] for k in ("net","ex3"))<=0):
                            errors.append("/".join((mode,sc,w,"stability")))
                    if label=="ten":
                        paired=daily.sum(1)
                        stats["model_advantage"]=describe(primary[w].sum(1)-paired)
                        stats["bounds"]=e.r.perf.bootstrap(primary[w].mean(0),daily.mean(0))["vs_price"]
                        if w=="combined" and sc=="normal" and stats["bounds"]["low"]<=0:
                            errors.append(mode+"/vs_ten")
                    for j,day in enumerate(blocks[w]):
                        if day in books:
                            item=describe(daily[:,j])
                            contributions.append((mode,sc,label,w,day,*item.values()))
                print(mode,sc,label,round(group["combined"]["net"]["median"],2),
                      round(group["prints"]["net"]["median"],2),execute.cache_info().currsize,flush=True)
    m.check(references==72 and code==version(),"Missing endpoints")
    m.save_csv(ROOT/"paths.csv","mode costs arm window trial net ex3 dd fills stops halt halt_ex3",records)
    m.save_csv(ROOT/"days.csv","mode costs arm window day mean median positive p05 p95 low high",contributions)
    m.save_csv(ROOT/"clocks.csv","day trial buy sell",[(day,i,*v) for day,items in schedule.items() for i,v in enumerate(items)])
    result=dict(code=code,groups=groups,checked=total,distinct=execute.cache_info().currsize,paths=len(records),
        references=references,passed=not errors,errors=errors,
        files={k:m.digest(ROOT/k) for k in ("paths.csv","days.csv","clocks.csv")})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(errors)


if __name__=="__main__":
    m.lower_priority()
    run()
