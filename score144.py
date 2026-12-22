"""Paired first, rearmed and continuous signal simulations."""
import json
import numpy as np
import markets144 as data
import repeat144 as b
from markets144 import e,ROOT,m,LOAD,WINDOWS,z


def version():
    return dict(data.version(),**{k:m.digest(m.BASE/k) for k in ("repeat144.py","score144.py")})


def issues(groups):
    failures=[]
    for win,scenarios in groups.items():
        for sc,res in scenarios.items():
            current=res["arms"][b.PRIMARY]
            base=res["arms"]["fast_first_learned"]
            for tag,v in current.items():
                ref=base[tag]
                if v["net"]<=0 or v["halt"] or v["residual"]:
                    failures.append("/".join((win,sc,tag,"risk")))
                if v["net"]<ref["net"]-1e-8 or v["drawdown_pct"]>ref["drawdown_pct"]+1e-8:
                    failures.append("/".join((win,sc,tag,"comparison")))
            if win=="combined" and sc=="normal":
                if current["standard"]["repeat_days"]<20:
                    failures.append("sample")
                if res["bounds"][b.PRIMARY]["low"]<=0:
                    failures.append("uncertain")
    return failures


def run():
    code=version()
    prior=LOAD(z.ROOT/"result.json")["groups"]
    m.check(LOAD(z.ROOT/"audit.json")["source"]==m.digest(z.ROOT/"result.json"),"Invalid controls")
    events,fetch,prints=data.prepare()
    print("trades",prints,flush=True)
    daily=[]
    orders=[]
    groups={}
    checked=controls=0
    for win,days in WINDOWS.items():
        groups[win]={}
        for sc in e.RULES:
            arms={}
            pnl={}
            for arm in b.ARMS:
                scores=arms[arm]={}
                rule,policy=arm.rsplit("_",1)
                def play(omit=()):
                    return b.replay(days,events,fetch,arm,sc,omit)
                full=play()
                skip=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
                for tag,acc in (("standard",full),("ex3",play(skip))):
                    extra=b.verify(acc,days,events)
                    stats=scores[tag]=e.z.describe(acc)
                    if rule.endswith("first"):
                        label=("fast" if rule=="fast_first" else "either")+"_"+policy
                        ref=prior[win][sc]["arms"][label][tag]
                        m.check(all(ref[k]==v for k,v in stats.items()),"First-only mismatch")
                        controls+=1
                    stats.update(extra)
                    checked+=len(acc.ledger)
                    txs={(d,t):tx for d,t,k,cap,tx in acc.ledger}
                    for d,t,k,family,_,_,cap,filled,net in acc.orders:
                        tx=txs.get((d,t))
                        orders.append((win,sc,arm,tag,d,t,k,family,cap,int(filled),net,
                           tx.trigger if tx else -1,tx.sell_last if tx else -1,tx.reason if tx else ""))
                    daily.extend((win,sc,arm,tag,d,v) for d,v in acc.daily.items())
                pnl[arm]=np.array(list(full.daily.values()))
            bounds={}
            for arm in b.ARMS:
                rule,policy=arm.rsplit("_",1)
                if rule.endswith("first"):
                    continue
                control=rule.split("_")[0]+"_first_"+policy
                bounds[arm]=e.r.perf.bootstrap(pnl[arm],pnl[control])["vs_price"]
            groups[win][sc]=dict(arms=arms,bounds=bounds)
            print(win,sc,[round(arms[rule+"_learned"]["standard"]["net"],2) for rule in b.RULES],flush=True)
    m.save_csv(ROOT/"daily.csv","window scenario arm tag day net",daily)
    m.save_csv(ROOT/"orders.csv","window scenario arm tag day minute asset origin cap filled net trigger last_us reason",orders)
    failures=issues(groups)
    m.check(controls==96 and version()==code,"Incomplete controls")
    result=dict(code=code,groups=groups,checked=checked,prints=prints,distinct=fetch.cache_info().currsize,
                controls=controls,passed=not failures,failures=failures,
                files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(checked,failures)


if __name__=="__main__":
    m.lower_priority()
    run()
