"""Chronological early-history check of fixed 105 conditions. No forward-trained models."""
from functools import lru_cache
import json
import numpy as np
import tapes156 as t
from tapes156 import m,e,ROOT,CUT,LOAD,sim

COSTS=("normal","late","thin","combined_stress")
CAPS=(125,500)


def version():
    return dict(t.version(),**{k:m.digest(m.BASE/k) for k in ("score156.py","reports/early156/tapes.json",
        "reports/early156/archives.json","capacity111.py","performance95.py","account95.py")})


def read():
    info=t.read()
    files=LOAD(ROOT/"tapes.json")
    m.check(files["code"]==t.version() and files["manifest"]==m.digest(ROOT/"archives.json"),"Changed tapes")
    records={(r["quote"],r["day"],r["asset"]):r for r in files["rows"]}
    m.check(len(records)==len(files["rows"])==len(info["events"]),"Missing signal days")
    calendars={q:{d:dict(signal=None) for d,state in days.items() if state!="partial"} for q,days in info["calendar"].items()}
    for q,d,at,k in info["events"]:
        m.check(info["calendar"][q][d]=="complete" and records[q,d,k]["key"][3]==at and
                calendars[q][d]["signal"] is None,"Bad calendar")
        m.check(("gap" in records[q,d,k])==((k+q,d) in t.GAPS),"Unexpected gap")
        if "gap" not in records[q,d,k]:
            calendars[q][d]["signal"]=dict(asset=k,immediate=at)
    m.check(len(calendars["USDC"])==24 and len(calendars["USDT"])==365,"Incomplete coverage")
    return records,calendars


def load(record):
    path=CUT/record["name"]
    m.check(m.digest(path)==record["sha"],"Changed print window")
    with np.load(path,allow_pickle=False) as data:
        return e.o.f.Market(data["data"],data["close"])


def failures(groups,bounds):
    errors=[]
    for cost in COSTS:
        main=groups[cost]["125"]
        if main["full"]["active_days"]<30:
            errors.append(cost+"/sample")
        for kind,stats in main.items():
            if stats["halt"] or stats["residual"] or stats["net"]<=0:
                errors.append(cost+"/"+kind)
    if bounds["low"]<=0:
        errors.append("confidence")
    return errors


def run():
    code=version()
    records,calendars=read()
    groups={}
    daily=[]
    orders=[]
    count=0
    @lru_cache(None)
    def market(quote,day,k):
        return load(records[quote,day,k])
    for quote,days in calendars.items():
        def fetch(day,at,budget,cost):
            k=days[day]["signal"]["asset"]
            market_data=market(quote,day,k)
            return sim.checked(market_data,budget,e.RULES[cost],"hour",(day,at,k),{},None)
        summary=groups[quote]={}
        for sc in COSTS:
            out=summary[sc]={}
            for cap in CAPS:
                result=out[str(cap)]={}
                full=e.z.replay(days,fetch,cap,sc)
                exclude=tuple(sorted((d for d in days if full.daily[d]>0),key=full.daily.get,reverse=True)[:3])
                alt=e.z.replay(days,fetch,cap,sc,exclude)
                if len(exclude)==3:
                    count+=e.capacity.verify(days,{(str(cap),sc,"standard"):full,(str(cap),sc,"ex3"):alt})
                else:
                    count+=e.capacity.verify(days,{(str(cap),sc,"standard"):full})
                    m.check(quote=="USDC" and len(full.orders)<=1 and
                            (not alt.orders if exclude else alt.orders==full.orders)
                            and alt.daily=={d:0. if d in exclude else v for d,v in full.daily.items()},
                            "Wrong single-event exclusion")
                    count+=len(alt.ledger)
                for kind,acc in (("full",full),("ex3",alt)):
                    stats=acc.summary()
                    stats.update(omitted=acc.excluded,stops=sum(tx.reason=="risk" for *_,tx in acc.ledger))
                    result[kind]=stats
                    daily.extend((quote,sc,cap,kind,d,v) for d,v in acc.daily.items())
                    orders.extend((quote,sc,cap,kind,d,at,k,budget,int(filled),net) for
                                  d,at,k,_,_,_,budget,filled,net in acc.orders)
                if (quote,sc,cap)==("USDT","normal",125):
                    bounds=e.r.perf.bootstrap(list(full.daily.values()),[0.]*len(days))["vs_cash"]
                print(quote,sc,cap,len(full.ledger),round(full.cash-10000,2),round(alt.cash-10000,2),
                      full.halt,flush=True)
    m.check(code==version(),"Changed evidence")
    m.save_csv(ROOT/"orders.csv","quote cost cap kind day minute asset budget filled net",orders)
    m.save_csv(ROOT/"daily.csv","quote cost cap kind day net",daily)
    errors=failures(groups["USDT"],bounds)
    result=dict(code=code,groups=groups,checked=count,files={k:m.digest(ROOT/k) for k in ("daily.csv","orders.csv")},
                usdt_bounds=bounds,errors=errors,reference_passed=not errors)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(bounds,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
