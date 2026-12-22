"""Paired learned vs deterministic exits on frozen calendars."""
import json
import numpy as np
import replay134 as r
from replay134 import ROOT,TEST,SC,WINDOWS,OUTLIER,m,a,s,l,ARMS


def version():
    return dict(l.version(),**{k:m.digest(m.BASE/k) for k in ("score134.py","replay134.py","reports/paths134/fit.json")})


def forecast(details,events,entry):
    cases={(day,g[entry][0],m.ASSETS[g[entry][1]]) for day,g in events.items() if entry in g}
    subset=[d for d in details if d[:3] in cases and d[-1] is not None]
    d,p,base,actual=np.array([v[-4:] for v in subset]).T
    return dict(n=len(p),won=int((actual>0).sum()),p=float(p.mean()),sell=int((d>0).sum()),
            brier=float(np.mean((p-(actual>0))**2)),constant=float(np.mean((base-(actual>0))**2)),
            mse=float(np.mean((d-actual)**2)),zero=float(np.mean(actual**2)))


def run():
    code=version()
    prior=a.ready94.load(l.p.z.ROOT/"result.json")
    m.check(prior["code"]==l.p.z.version(),"Invalid comparison")
    args=r.inputs()
    full,details=r.replay(*args)
    print("full",len(details),flush=True)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in full.items()}
    alt,_=r.replay(*args,skip=skip)
    print("ex3",flush=True)
    no_oct,_=r.replay(*args,skip={k:(OUTLIER,) for k in full})
    periods={}
    orders=[]
    daily=[]
    passed=True
    for w,days in WINDOWS.items():
        scenarios={}
        for sc in SC:
            arms={}
            pnl={}
            for entry,name in ARMS:
                arm=entry+"_"+name
                key=w,sc,entry,name
                rec=dict(omitted=skip[key])
                for tag,group in (("standard",full),("ex3",alt),("without_oct10",no_oct)):
                    if tag=="without_oct10" and OUTLIER not in days:
                        continue
                    acc=group[key]
                    stats=acc.summary()
                    if name=="hour":
                        old=prior["periods"][w]["scenarios"][sc]["arms"][entry][tag]
                        m.check(all(v==old[k] for k,v in stats.items()),"133 mismatch")
                    if arm=="risk_learned":
                        passed=passed and stats["net"]>0 and not (stats["residual"] or stats["halt"])
                        if tag=="standard" and sc=="normal":
                            passed=passed and stats["active_days"]>=30
                    if tag=="standard":
                        pnl[arm]=np.asarray(list(acc.daily.values()))
                    rec[tag]=dict(**stats,stops=sum(tx.reason=="risk" for *_,tx in acc.ledger),
                            early=sum(tx.reason=="model" and tx.trigger<t+60 for _,t,_,_,tx in acc.ledger))
                    fills={day:tx for day,_,_,_,tx in acc.ledger}
                    for day,t,k,_,_,_,cap,filled,net in acc.orders:
                        tx=fills.get(day)
                        orders.append((*key,tag,day,t,k,cap,filled,net,tx.reason if tx else "miss",
                                      tx.trigger-t if tx else -1))
                    daily.extend((*key,tag,day,net) for day,net in acc.daily.items())
                arms[arm]=rec
            ci=s.bootstrap(pnl["risk_learned"],pnl["risk_hour"])
            ci["vs_hour"]=ci.pop("vs_price")
            for k in ("risk_five","broad3_hour"):
                ci["vs_"+k]=s.bootstrap(pnl["risk_learned"],pnl[k])["vs_price"]
            if w=="combined" and sc=="normal":
                passed=passed and all(r["low"]>0 for r in ci.values())
            scenarios[sc]=dict(arms=arms,bounds=ci)
            print(w,sc,[round(sum(v),2) for v in pnl.values()],flush=True)
        periods[w]=dict(scenarios=scenarios)
    m.save_csv(ROOT/"events.csv","day minute asset paid learned hour five continuation steps trigger delta prob base actual",details)
    m.save_csv(ROOT/"orders.csv","window scenario entry rule sample day minute asset cap filled net reason age",orders)
    m.save_csv(ROOT/"daily.csv","window scenario entry rule sample day net",daily)
    m.check(code==version(),"Changed evidence")
    out=dict(code=code,periods=periods,passed=passed,diagnostics={k:forecast(details,args[0],k) for k in r.ENTRIES},
             files={k:m.digest(ROOT/k) for k in ("events.csv","orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
