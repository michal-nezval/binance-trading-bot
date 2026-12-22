"""Audit faster entries at fixed, prospectively specified clocks on USDC."""
from functools import lru_cache
import json
import fast148 as f
from fast148 import d,e,m,CLOCKS
import score147 as prior
from readiness148 import ROOT


def version():
    return {**prior.version(),**{k:m.digest(m.BASE/k) for k in ("fast148.py","score148.py","plan148.json",
            "readiness148.py","reports/delay147/result.json","reports/delay147/audit.json")}}


def bounds(a,b):
    return e.r.perf.bootstrap(list(a.daily.values()),list(b.daily.values()))["vs_price"]


def run():
    code=version()
    ref=prior.LOAD(e.ROOT/"result.json")
    for path in (d.ROOT,e.ROOT):
        m.check(prior.LOAD(path/"audit.json")["source"]==m.digest(path/"result.json"),"Invalid source")
    m.check(prior.LOAD(d.ROOT/"result.json")["code"]==prior.version(),"Changed 147")
    blocks,books,x,models=e.inputs()
    @lru_cache(None)
    def order(day,t,cap,cost,name,clock):
        book,key=books[day]
        m.check(t==key[1],"Changed signal")
        return f.checked(book,key,cap,e.RULES[cost],name,x,models,clock)
    failures=[]
    rows=[]
    groups={}
    checked=references=0
    for w,events in blocks.items():
        groups[w]={}
        for sc in prior.COSTS:
            out=groups[w][sc]={}
            for label,(size,name) in d.ARMS.items():
                accounts={}
                items={}
                for arm,clock in CLOCKS.items():
                    def fetch(day,t,cap,cost):
                        return order(day,t,cap,cost,name,clock)
                    full=accounts[arm]=e.z.replay(events,fetch,size,sc)
                    omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
                    ex=e.z.replay(events,fetch,size,sc,omit)
                    checked+=e.capacity.verify(events,{(str(size),sc,"standard"):full,(str(size),sc,"ex3"):ex})
                    if arm=="standard":
                        controls=ref["groups"][w][sc]["arms"][name][str(size)]
                        prior.check_reference(full,controls["standard"])
                        prior.check_reference(ex,controls["ex3"])
                        references+=2
                    items[arm]=dict(full=e.z.describe(full),ex3=e.z.describe(ex))
                    if w=="combined":
                        for day,t,k,cap,tx in full.ledger:
                            rows.append((sc,label,arm,day,t,k,cap,tx.paid,tx.price,tx.buy_first,tx.buy_last,
                                         tx.trigger,tx.reason,tx.sell_first,tx.sell_last,tx.net))
                comparisons={arm:bounds(accounts["early"],accounts[arm]) for arm in ("standard","equal")}
                out[label]=dict(arms=items,vs=comparisons,
                                effects=f.attribution(accounts["early"],accounts["standard"]))
                if label=="model":
                    for kind,stats in items["early"].items():
                        if stats["halt"] or stats["residual"] or stats["net"]<=0:
                            failures.append("/".join((w,sc,kind,"stability")))
                    for arm,interval in comparisons.items():
                        if interval["net"]<=0 or (w=="combined" and sc=="normal" and interval["low"]<=0):
                            failures.append("/".join((w,sc,arm,"improvement")))
            print(w,sc,{k:round(v["full"]["net"],2) for k,v in out["model"]["arms"].items()},flush=True)
    m.check(references==36 and code==version(),"Missing endpoints or changed code")
    ROOT.mkdir(exist_ok=True,parents=True)
    file=ROOT/"trades.csv"
    m.save_csv(file,"cost arm clock day minute asset budget paid price buy_first buy_last trigger reason sell_first sell_last net",rows)
    result=dict(code=code,groups=groups,checked=checked,references=references,trades=m.digest(file),
                passed=not failures,errors=failures)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(checked,failures)


if __name__=="__main__":
    m.lower_priority()
    run()
