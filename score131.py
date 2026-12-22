"""One position per account and an independent 125 USDC outcome per opportunity."""
import csv
import json
from collections import defaultdict
import numpy as np
import recovery131 as z
from recovery131 import ROOT,TEST,a,m,o,s,r

ARMS=("shape","size","all","deep")
SC=o.SCENARIOS


def version():
    return dict(z.version(),**{k:m.digest(m.BASE/k) for k in ("score131.py","reports/recovery131/fit.json",
              "replay123.py","check108.py","performance95.py","tape100.py","tape95.py")})


def read():
    info=a.ready94.load(ROOT/"fit.json")
    m.check(info["code"]==z.version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad forecasts")
    events=defaultdict(list)
    with (ROOT/"scores.csv").open(newline="") as src:
        for row in csv.DictReader(src):
            events[row["day"]].append(row)
    m.check(len(events)==275 and sum(map(len,events.values()))==info["test"] and
            sum(int(r["deep"]) for rows in events.values() for r in rows)==20,"Coverage mismatch")
    return events


def selected(row,arm):
    if arm=="all":
        return True
    return float(row[arm])>0


def replay(events,files,skip=None):
    accounts={(sc,k):s.q.Account(k,sc,diagnostics=False,excluded=() if skip is None else skip[sc,k])
              for sc in SC for k in ARMS}
    outcomes=[]
    blank=np.zeros((o.N,8))
    for day in TEST:
        books={}
        def market(k):
            if k not in books:
                books[k]=s.sim.tape.read(day,m.ASSETS[k],files)
            return books[k]
        scores={arm:blank.copy() for arm in ARMS}
        for row in events.get(day,[]):
            t=int(row["minute"])
            k=m.ASSETS.index(row["asset"])
            for arm in ARMS:
                scores[arm][t//5,k]=float(selected(row,arm))
            if skip is None:
                tx=s.q.order(market(k),t//5,o.f.TICKET,"normal",s.hold,False)
                s.verify.verify(market(k),t,o.f.TICKET,"normal",tx,t+60)
                outcomes.append((day,t,row["asset"],int(row["deep"]),float(row["drop"]),
                    float(row["shape"]),float(row["size"]),float(row["p_shape"]),float(row["p_size"]),
                    tx.paid if tx else 0.,tx.net if tx else 0.,int(tx is not None and tx.reason=="risk")))
        for (sc,arm),acc in accounts.items():
            n,b=len(acc.orders),len(acc.ledger)
            acc.day(day,scores[arm],blank,blank,market,lambda k,t,state:s.hold(t,state))
            fills={t:tx for _,t,_,_,tx in acc.ledger[b:]}
            for _,t,asset,_,_,_,cap,filled,_ in acc.orders[n:]:
                tx=fills.get(t)
                m.check(filled==(tx is not None),"Order mismatch")
                s.verify.verify(market(m.ASSETS.index(asset)),t,cap,sc,tx,t+60)
    return accounts,outcomes


def diagnostics(rows):
    x=np.array([v[5:] for v in rows if v[9]>0])
    paid,net=x[:,4],x[:,5]
    stats=dict(n=len(rows),filled=len(x),days=len({r[0] for r in rows}),wins=int((net>0).sum()),
               stops=int(x[:,6].sum()))
    for i,k in enumerate(ARMS[:2]):
        take=x[:,i]>0
        stats[k]=dict(brier=float(np.mean((x[:,i+2]-(net>0))**2)),prob=float(x[:,i+2].mean()),
            mse=float(np.average((x[:,i]-net/paid)**2,weights=paid)),
            accepted=int(take.sum()),wins=int((net[take]>0).sum()),stops=int(x[take,6].sum()),
            net=float(net[take].sum()),rejected=float(net[~take].sum()))
    return stats


def eligible(record):
    return record["active_days"]>=30 and record["net"]>0 and not (record["halt"] or record["residual"])


def run():
    code=version()
    prior=m.BASE/"reports/shocks104"
    m.check(a.ready94.load(prior/"audit.json")["source"]==m.digest(prior/"result.json"),"Prior audit")
    control=a.ready94.load(prior/"result.json")["groups"]["prints"]
    events=read()
    files=s.sim.tape.manifest()
    full,results=replay(events,files)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in full.items()}
    alt,_=replay(events,files,skip)
    diag=dict(all=diagnostics(results),deep=diagnostics([v for v in results if v[3]]))
    passed=all(diag["all"]["shape"][k]<diag["all"]["size"][k] for k in ("brier","mse"))
    orders=[]
    daily=[]
    info={}
    for sc in SC:
        arms={}
        pnl={}
        for arm in ARMS:
            key=sc,arm
            rec=dict(omitted=skip[key])
            for tag,group in (("standard",full),("ex3",alt)):
                acc=group[key]
                stats=acc.summary()
                if arm=="deep":
                    old=control[sc]["arms"]["immediate"][tag]
                    m.check(all(v==old[k] for k,v in stats.items()),"104 differs")
                if arm=="shape":
                    passed=passed and eligible(stats)
                if tag=="standard":
                    pnl[arm]=list(acc.daily.values())
                rec[tag]=dict(**stats,stops=sum(tx.reason=="risk" for *_,tx in acc.ledger))
                orders.extend((*key,tag,day,t,k,cap,filled,net) for day,t,k,_,_,_,cap,filled,net in acc.orders)
                daily.extend((*key,tag,day,net) for day,net in acc.daily.items())
            arms[arm]=rec
            print(sc,arm,rec["standard"]["filled"],rec["standard"]["active_days"],
                  round(rec["standard"]["net"],2),round(rec["ex3"]["net"],2),flush=True)
        bounds={}
        for k in ARMS[1:]:
            b=s.bootstrap(pnl["shape"],pnl[k])
            bounds["vs_cash"]=b["vs_cash"]
            bounds["vs_"+k]=b["vs_price"]
        if sc=="normal":
            passed=passed and all(r["low"]>0 for r in bounds.values())
        info[sc]=dict(arms=arms,bounds=bounds)
    m.save_csv(ROOT/"events.csv","day minute asset deep drop shape size p_shape p_size paid net stop",results)
    m.save_csv(ROOT/"orders.csv","scenario arm sample day minute asset cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","scenario arm sample day net",daily)
    m.check(code==version(),"Changed evidence")
    out=dict(code=code,diag=diag,scenarios=info,passed=passed,
             files={k:m.digest(ROOT/k) for k in ("events.csv","orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
