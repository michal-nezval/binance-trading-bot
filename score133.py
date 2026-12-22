"""Apply a frozen warning and reconcile the opportunity cost of waiting."""
import csv
import json
import numpy as np
from hazard133 import ROOT,ref,m,a,b,MODELS,model,label
import hazard133 as h
from score132 import WINDOWS,SC,OUTLIER,f,s

# The replay engine in 132 accepts exactly four slots. Only their calendars drive trading.
SLOTS={"risk":"loose2","distance":"loose3","broad2":"broad2","broad3":"broad3"}
ARMS=tuple(SLOTS)


def version():
    return dict(h.version(),**{k:m.digest(m.BASE/k) for k in ("score133.py","reports/hazard133/fit.json")})


def choose(early,deep,p,base):
    if early==deep:
        return early
    m.check(0<=p<=1 and 0<base<1,"Invalid probability")
    return deep if p>base else early


def schedule():
    fit=a.ready94.load(ROOT/"fit.json")
    m.check(fit["code"]==h.version() and all(m.digest(ROOT/k)==v for k,v in fit["files"].items()),"Forecast mismatch")
    with (ROOT/"forecasts.csv").open(newline="") as src:
        scores={r["day"]:r for r in csv.DictReader(src)}
    base=fit["base"]
    signals={}
    predictions={}
    for day,group in ref.schedule().items():
        early,deep=group.get("broad2"),group.get("broad3")
        if early is None:
            continue
        selected=dict(broad2=early,broad3=deep)
        if early!=deep:
            row=scores.pop(day)
            m.check((int(row["minute"]),m.ASSETS.index(row["asset"]))==early,"Misplaced warning")
            predictions[day]=dict(target=label(early[0],deep[0] if deep else None),
                                  **{k:float(row[k]) for k in MODELS})
        for k in MODELS:
            selected[k]=choose(early,deep,predictions.get(day,{}).get(k),base)
        signals[day]={SLOTS[k]:v for k,v in selected.items() if v}
    m.check(not scores and len(predictions)==fit["test"],"Missing predictions")
    return signals,predictions,base


def replay(events,early,files,skip=None):
    names={v:k for k,v in SLOTS.items()}
    mapping=None if skip is None else {(w,sc,SLOTS[k]):v for (w,sc,k),v in skip.items()}
    accounts,outcomes=ref.replay(events,early,files,mapping)
    return ({(w,sc,names[k]):v for (w,sc,k),v in accounts.items()},
            {(day,names[k]):v for (day,k),v in outcomes.items()})


def metrics(y,p,base):
    pos=p[y==1]
    neg=p[y==0]
    m.check(len(pos)>0 and len(neg)>0,"One label only")
    auc=float(((pos[:,None]>neg)+.5*(pos[:,None]==neg)).mean())
    alert=p>base
    tp=int(y[alert].sum())
    return dict(auc=auc,brier=float(np.mean((p-y)**2)),prob=float(p.mean()),alerts=int(alert.sum()),
        tp=tp,precision=tp/int(alert.sum()) if alert.any() else None,recall=tp/len(pos))


def diagnostics(days,forecast,base,values):
    ds=[d for d in days if d in forecast]
    y=np.array([forecast[d]["target"] for d in ds])
    out=dict(days=len(ds),events=int(y.sum()),constant=metrics(y,np.full(len(y),base),base))
    def net(d,k):
        return values[d,k][-1] if (d,k) in values else 0.
    for arm in MODELS:
        p=np.array([forecast[d][arm] for d in ds])
        info=metrics(y,p,base)
        groups={}
        for i,d in enumerate(ds):
            alert=p[i]>base
            key=("true_" if alert==bool(y[i]) else "false_")+("alert" if alert else "clear")
            rec=groups.setdefault(key,dict(n=0,immediate=0.,wait=0.,chosen=0.,skipped_winners=0,missed_net=0.))
            b2,b3,own=(net(d,k) for k in ("broad2","broad3",arm))
            m.check(own==(b3 if alert else b2),"Clock mismatch")
            rec["n"]+=1
            rec["immediate"]+=b2
            rec["wait"]+=b3
            rec["chosen"]+=own
            if alert and b2>0:
                rec["skipped_winners"]+=1
                rec["missed_net"]+=b2
        out[arm]=dict(**info,groups=groups)
    return out


def bounds(p):
    z=s.bootstrap(p["risk"],p["distance"])
    z["vs_distance"]=z.pop("vs_price")
    for k in ("broad2","broad3"):
        z["vs_"+k]=s.bootstrap(p["risk"],p[k])["vs_price"]
    return z


def run():
    code=version()
    prior=a.ready94.load(ref.ROOT/"result.json")
    m.check(prior["code"]==ref.version(),"Changed comparison")
    events,forecast,base=schedule()
    inputs=events,f.manifest(),s.sim.tape.manifest()
    full,values=replay(*inputs)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in full.items()}
    alt,_=replay(*inputs,skip=skip)
    no_oct,_=replay(*inputs,skip={k:(OUTLIER,) for k in full})
    passed=True
    periods={}
    orders=[]
    daily=[]
    for w,days in WINDOWS.items():
        diag=diagnostics(days,forecast,base,values)
        if w=="combined":
            passed=passed and all(diag["risk"]["brier"]<diag[k]["brier"] for k in ("constant","distance"))
        scenarios={}
        for sc in SC:
            arms={}
            pnl={}
            for arm in ARMS:
                key=w,sc,arm
                rec=dict(omitted=skip[key])
                for tag,group in (("standard",full),("ex3",alt),("without_oct10",no_oct)):
                    if tag=="without_oct10" and OUTLIER not in days:
                        continue
                    acc=group[key]
                    stats=acc.summary()
                    if arm in ("broad2","broad3"):
                        old=prior["periods"][w]["scenarios"][sc]["arms"][arm][tag]
                        m.check(all(v==old[k] for k,v in stats.items()),"132 replication")
                    if arm=="risk":
                        passed=passed and stats["net"]>0 and not (stats["residual"] or stats["halt"])
                        if tag=="standard" and sc=="normal":
                            passed=passed and stats["active_days"]>=30
                    if tag=="standard":
                        pnl[arm]=np.asarray(list(acc.daily.values()))
                    rec[tag]=dict(**stats,stops=sum(tx.reason=="risk" for *_,tx in acc.ledger))
                    orders.extend((*key,tag,day,t,k,cap,filled,net) for day,t,k,_,_,_,cap,filled,net in acc.orders)
                    daily.extend((*key,tag,day,net) for day,net in acc.daily.items())
                arms[arm]=rec
            ci=bounds(pnl)
            if w=="combined" and sc=="normal":
                passed=passed and all(r["low"]>0 for r in ci.values())
            scenarios[sc]=dict(arms=arms,bounds=ci)
            print(w,sc,[(k,round(v["standard"]["net"],2),round(v["ex3"]["net"],2)) for k,v in arms.items()],flush=True)
        periods[w]=dict(diagnostics=diag,scenarios=scenarios)
    m.save_csv(ROOT/"events.csv","day arm minute asset filled paid net",[(*k,*v) for k,v in values.items()])
    m.save_csv(ROOT/"orders.csv","window scenario arm sample day minute asset cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","window scenario arm sample day net",daily)
    m.check(code==version(),"Changed evidence")
    out=dict(code=code,periods=periods,passed=passed,files={k:m.digest(ROOT/k) for k in ("events.csv","orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
