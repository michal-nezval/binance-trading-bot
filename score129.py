"""Event-relative responses and chronological trading on the same proposed entries."""
import csv
import json
from collections import defaultdict
import numpy as np
import account95 as q
import replay123 as verify
import simulate100 as sim
import catch129 as c
from catch129 import ROOT,WINDOWS,ARMS,HORIZONS,m,a,o,DAYS,bootstrap

STEP=o.f.STEP
SCENARIOS=o.SCENARIOS


def hold(slot,state):
    elapsed=round(np.expm1(float(state[0,0])))
    m.check(0<elapsed<=60 and elapsed%STEP==0,"Invalid clock")
    return (1. if elapsed==60 else -1.,.5,.5)


def version():
    return dict(c.version(),**{k:m.digest(m.BASE/k) for k in ("score129.py","reports/catch129/signals.json",
        "account95.py","check108.py","replay123.py","simulate100.py","tape100.py","plan100.json")})


def read():
    info=a.ready94.load(ROOT/"signals.json")
    m.check(info["code"]==c.version() and info["verified"]==a.verified() and
            all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad inputs")
    with (ROOT/"signals.csv").open(newline="") as src:
        rows=list(csv.DictReader(src))
    with (ROOT/"weights.csv").open(newline="") as src:
        weights={(r["day"],r["asset"]):float(r["beta"]) for r in csv.DictReader(src)}
    events=defaultdict(list)
    for row in rows:
        day=row["day"]
        at=int(row["minute"])
        k=m.ASSETS.index(row["lag"])
        m.check(day in DAYS and at%STEP==0 and at//STEP in c.SLOTS and k>=2 and
                weights[day,row["lag"]]==float(row["beta"]) and float(row["gap"])>=2*c.COST,"Bad event")
        events[day].append(row)
    m.check(len(rows)==info["events"]==len({(r["day"],r["minute"]) for r in rows}) and
            len(events)==info["active"] and len(weights)==6*len(DAYS),"Bad records")
    return events,weights


def matched(rows,weights,market,pairs,details):
    for row in rows:
        at=int(row["minute"])
        day=row["day"]
        k=m.ASSETS.index(row["lag"])
        close=np.stack([market(i).close for i in range(8)])
        realized=np.log(close[:,at-1+np.asarray(HORIZONS)*STEP]/close[:,at-1,None])
        leader=realized[:2].mean(0)
        beta=np.array([weights[day,g] for g in m.ASSETS[2:]])
        residual=realized[2:]-beta[:,None]*leader
        net=[]
        for i,asset in enumerate(m.ASSETS):
            tx=q.order(market(i),at//STEP,o.f.TICKET,"normal",hold,False)
            verify.verify(market(i),at,o.f.TICKET,"normal",tx,at+60)
            pnl=tx.net if tx else 0.
            net.append(pnl)
            details.append((day,at,asset,i==k,tx is not None,tx.paid if tx else 0.,pnl,
                            tx.trigger if tx else -1,tx.last if tx else -1,tx.left if tx else 0.))
        others=np.delete(net[2:],k-2)
        peers=np.delete(residual,k-2,axis=0)
        pairs.append((day,at,row["lag"],float(row["gap"]),net[k],float(others.mean()),
                      net[m.ASSETS.index(row["front"])],net[0],net[1],
                      *realized[k],*residual[k-2],*peers.mean(0)))


def paired_metrics(pairs,days):
    ids={day:i for i,day in enumerate(days)}
    rows=[row for row in pairs if row[0] in ids]
    if not rows:
        return dict(n=0,days=0,passed=False)
    index=np.asarray([ids[r[0]] for r in rows])
    values=np.asarray([r[3:] for r in rows])
    count=np.bincount(index,minlength=len(days))
    active=count>0
    def average(delta):
        summed=np.bincount(index,weights=delta,minlength=len(days))
        daily=summed/np.maximum(count,1)
        ci=bootstrap(summed/len(rows),np.zeros(len(days)))["vs_cash"]
        return dict(event=ci,day=float(daily[active].mean()),days_better=int((summed>0).sum()))
    result=dict(n=len(rows),days=int(active.sum()),lag=average(values[:,1]),peers=average(values[:,2]),
                gain=average(values[:,1]-values[:,2]),vs_front=average(values[:,1]-values[:,3]),
                avg_gap_bp=float(values[:,0].mean()*10000))
    for j,h in enumerate(HORIZONS):
        result[str(h*STEP)]=dict(raw_bp=average(values[:,6+j]*10000),
                    residual_bp=average(values[:,9+j]*10000),
                    vs_peers_bp=average((values[:,9+j]-values[:,12+j])*10000))
    result["passed"]=result["gain"]["event"]["low"]>0
    return result


def replay(events,weights,files,skip=None):
    accounts={(window,sc,arm):q.Account(arm,sc,diagnostics=False,
              excluded=() if skip is None else skip[window,sc,arm])
              for window in WINDOWS for sc in SCENARIOS for arm in ARMS}
    details=[]
    pairs=[]
    for di,day in enumerate(DAYS):
        rows=events.get(day,[])
        books={}
        def market(k):
            if k not in books:
                books[k]=sim.tape.read(day,m.ASSETS[k],files)
            return books[k]
        if rows and skip is None:
            matched(rows,weights,market,pairs,details)
        blank=np.zeros((o.N,8))
        for arm in ARMS:
            scores=blank.copy()
            for row in rows:
                scores[int(row["minute"])//STEP,m.ASSETS.index(row[arm])]=1.
            for window in ("all","older" if di<c.SPLIT else "recent"):
                for sc in SCENARIOS:
                    account=accounts[window,sc,arm]
                    before=len(account.orders)
                    offset=len(account.ledger)
                    account.day(day,scores,blank,blank,market,lambda k,t,state:hold(t,state))
                    fills={at:tx for _,at,_,_,tx in account.ledger[offset:]}
                    for _,at,asset,_,_,_,cap,executed,net in account.orders[before:]:
                        tx=fills.get(at)
                        m.check(executed==(tx is not None),"Bad execution")
                        verify.verify(market(m.ASSETS.index(asset)),at,cap,sc,tx,at+60)
    return accounts,pairs,details


def run():
    code=version()
    signals,weights=read()
    files=sim.tape.manifest()
    main,pairs,details=replay(signals,weights,files)
    skip={k:tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3]) for k,acc in main.items()}
    alt,_,_=replay(signals,weights,files,skip)
    results={}
    orders=[]
    daily=[]
    for window,sl in WINDOWS.items():
        diag=paired_metrics(pairs,DAYS[sl])
        passed=diag["passed"]
        scenarios={}
        for sc in SCENARIOS:
            pnl={}
            arms={}
            for arm in ARMS:
                key=window,sc,arm
                record=dict(omitted=skip[key])
                for tag,group in (("all",main),("ex3",alt)):
                    acc=group[key]
                    stats=acc.summary()
                    stats["stops"]=sum(t.reason=="risk" for *_,t in acc.ledger)
                    record[tag]=stats
                    if arm=="lag":
                        passed=passed and stats["active_days"]>=30 and stats["net"]>0 and not (
                            stats["halt"] or stats["residual"])
                    if tag=="all":
                        pnl[arm]=list(acc.daily.values())
                    orders.extend((*key,tag,day,t,k,cap,filled,net) for day,t,k,_,_,_,cap,filled,net in acc.orders)
                    daily.extend((*key,tag,day,net) for day,net in acc.daily.items())
                arms[arm]=record
            bounds={"vs_cash":bootstrap(pnl["lag"],np.zeros(len(pnl["lag"])))["vs_cash"]}
            for k in ARMS[1:]:
                bounds["vs_"+k]=bootstrap(pnl["lag"],pnl[k])["vs_price"]
            if sc=="normal":
                passed=passed and all(v["low"]>0 for k,v in bounds.items() if k!="vs_raw")
            scenarios[sc]=dict(arms=arms,bounds=bounds)
            print(window,sc,[(k,round(sum(v),2)) for k,v in pnl.items()],flush=True)
        results[window]=dict(matched=diag,scenarios=scenarios,passed=bool(passed))
    m.save_csv(ROOT/"events.csv","day minute asset gap net other front btc eth raw5 raw15 raw60 residual5 residual15 residual60 other5 other15 other60",pairs)
    m.save_csv(ROOT/"alternatives.csv","day minute asset selected filled paid net trigger last left",details)
    m.save_csv(ROOT/"orders.csv","window scenario arm sample day minute asset cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","window scenario arm sample day net",daily)
    m.check(code==version(),"Changed evidence")
    out=dict(code=code,periods=results,passed=all(k["passed"] for k in results.values()),
             files={k:m.digest(ROOT/k) for k in ("events.csv","alternatives.csv","orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
