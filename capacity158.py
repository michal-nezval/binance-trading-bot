"""Precomputed regime predictions, new exact account paths and retrospective turnover controls."""
from functools import lru_cache
import json
import numpy as np
import score157 as s
from score157 import m,e,LOAD

ROOT=m.BASE/"reports/capacity158"
CAPS=(1000,2000)


def version():
    return dict(s.version(),**{k:m.digest(m.BASE/k) for k in ("plan158.json","capacity158.py",
                "reports/regime157/result.json","reports/regime157/audit.json")})


def match_cap(paid,target):
    amounts=np.array(paid,dtype=float)
    m.check(np.isfinite(amounts).all() and (amounts>=0).all() and (amounts<=2000).all() and
            0<target<=amounts.sum()+1e-8,"Unreachable turnover")
    lo,hi=0.,2000.
    for _ in range(52):
        mid=(lo+hi)/2
        if np.minimum(amounts,mid).sum()<target:
            lo=mid
        else:
            hi=mid
    return hi


def controls(books,trade,decisions,sc):
    rows=[]
    out={}
    base={d:trade(d,key[1],2000,sc) for d,(book,key) in books.items()}
    for name in s.MODELS:
        chosen={d for d in books if decisions[d,name]["take"]=="1"}
        paid=sum(v.paid for d,v in base.items() if v and d in chosen)
        ticket=match_cap([v.paid for v in base.values() if v],paid)
        grouped=[]
        for d,tx in sorted(base.items()):
            other=trade(d,books[d][1][1],ticket,sc)
            m.check(bool(tx)==bool(other),"Presence changed")
            if not tx:
                continue
            m.check(abs(other.paid-min(tx.paid,ticket))<1e-7 and not tx.left and not other.left,"Unmatched trade")
            grouped.append((d,d in chosen,tx.paid,tx.net,other.paid,other.net))
        rows.extend((sc,name,ticket,*row) for row in grouped)
        all_paid=sum(row[-2] for row in grouped)
        m.check(abs(all_paid-paid)<.01,"Unmatched total")
        selected=sum(row[3] for row in grouped if row[1])
        benchmark=sum(row[-1] for row in grouped)
        added=sum(row[3]-row[-1] for row in grouped if row[1])
        missed=sum(row[-1] for row in grouped if not row[1])
        m.check(abs(selected-benchmark-added+missed)<1e-7,"Wrong attribution")
        out[name]=dict(ticket=ticket,selected=selected,paid=paid,benchmark=benchmark,benchmark_paid=all_paid,
                       difference=selected-benchmark,added=added,missed=missed)
    return out,rows


def gate(groups,bounds):
    errors=[]
    for w,period in groups.items():
        for sc,res in period.items():
            for kind,stats in res["2000"]["regime"].items():
                if stats["halt"] or stats["residual"] or stats["net"]<=0 or stats["net"]<res["2000"]["all"][kind]["net"]:
                    errors.append("/".join((w,sc,kind)))
    if groups["combined"]["normal"]["2000"]["regime"]["standard"]["active_days"]<30:
        errors.append("sample")
    return errors+[k for k,v in bounds.items() if v["low"]<=0]


def run():
    code=version()
    m.check(LOAD(s.ROOT/"result.json")["code"]==s.version() and
            LOAD(s.ROOT/"audit.json")["source"]==m.digest(s.ROOT/"result.json"),"Invalid decisions")
    decisions=s.read()
    blocks,books,x,models=e.inputs()
    prior=LOAD(e.ROOT/"result.json")
    @lru_cache(None)
    def trade(d,at,cap,sc):
        book,key=books[d]
        m.check(at==key[1],"Time drift")
        return e.checked(book,cap,e.RULES[sc],"learned",key,x,models)
    groups={}
    pnl={}
    daily=[]
    orders=[]
    count=0
    for w,days in blocks.items():
        period=groups[w]={}
        for sc in e.RULES:
            res=period[sc]={}
            for cap in CAPS:
                arms=res[str(cap)]={}
                for name in s.ARMS:
                    events=s.screened(days,decisions,name)
                    full=e.z.replay(events,trade,cap,sc)
                    skip=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
                    alt=e.z.replay(events,trade,cap,sc,skip)
                    count+=e.capacity.verify(events,{(str(cap),sc,"standard"):full,(str(cap),sc,"ex3"):alt})
                    arms[name]={}
                    for kind,acc in (("standard",full),("ex3",alt)):
                        stats=e.z.describe(acc)
                        if name=="all":
                            before=prior["groups"][w][sc]["arms"]["learned"][str(cap)][kind]
                            m.check(all(before[k]==v for k,v in stats.items()),"Different baseline")
                        arms[name][kind]=stats
                        key=(w,sc,cap,name,kind)
                        daily.extend((*key,d,v) for d,v in acc.daily.items())
                        orders.extend((*key,d,t,k,budget,int(filled),v) for d,t,k,_,_,_,budget,filled,v in acc.orders)
                    if (w,sc,cap)==("combined","normal",2000):
                        pnl[name]=list(full.daily.values())
                if w=="combined":
                    print(sc,cap,[(name,round(v["standard"]["net"],2),round(v["ex3"]["net"],2))
                                   for name,v in arms.items()],flush=True)
    bounds={k:e.r.perf.bootstrap(pnl["regime"],pnl[k])["vs_price"] for k in ("all","depth")}
    diagnostic={}
    detail=[]
    for sc in e.RULES:
        diagnostic[sc],rows=controls(books,trade,decisions,sc)
        detail+=rows
    errors=gate(groups,bounds)
    ROOT.mkdir(exist_ok=True,parents=True)
    header="window cost limit model kind day "
    m.save_csv(ROOT/"daily.csv",header+"net",daily)
    m.save_csv(ROOT/"orders.csv",header+"minute asset cap filled net",orders)
    m.save_csv(ROOT/"controls.csv","cost model ticket day chosen paid net matched_paid matched_net",detail)
    files={k:m.digest(ROOT/k) for k in ("daily.csv","orders.csv","controls.csv")}
    m.check(code==version(),"Version drift")
    result=dict(code=code,groups=groups,bounds=bounds,errors=errors,checked=count,files=files,diagnostic=diagnostic)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(bounds,errors,diagnostic["normal"])


if __name__=="__main__":
    m.lower_priority()
    run()
