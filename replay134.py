"""One-position accounts with dynamic liquidation and identical entry schedules."""
import numpy as np
import liquidate134 as l
from paths134 import a,m,o,ref,s,ROOT,TEST,schedule,AGES,ENTRIES
from score132 import SC,WINDOWS,f,OUTLIER

POLICIES=("learned","hour","five")
ARMS=tuple((entry,policy) for entry in ENTRIES for policy in POLICIES)


def inputs():
    fit=a.ready94.load(ROOT/"fit.json")
    meta=l.verify()
    m.check(fit["code"]==l.version() and fit["sha"]==m.digest(ROOT/"targets.csv"),"Changed training")
    x={(*l.key(r),int(r["age"])):np.array([float(r[k]) for k in l.NAMES]) for r in l.read("paths.csv")}
    events=schedule()
    m.check(len(x)==meta["test"]==sum(len(set(group.values())) for group in events.values())*len(AGES),
            "Wrong path size")
    return events,x,fit["models"],f.manifest(),s.sim.tape.manifest()


def policy(name,key,x,models,log):
    def act(slot,state):
        age=slot*5-key[1]
        m.check(age==round(np.expm1(float(state[0,0]))) and 0<age<=60,"Age mismatch")
        if age==60 or name=="five":
            return 1.,.5,.5
        if name=="hour":
            return -1.,.5,.5
        delta,p,base=l.decision(models,age,x[(*key,age)],float(state[0,3]))
        log.append((age,delta,p,base))
        if age==5 and name=="continue":
            return -1.,p,base
        return delta,p,base
    return act


def check(book,key,cap,sc,tx,name,log):
    age=5 if name=="five" else next((age for age,v,_,_ in log if v>0 and
                                      not (name=="continue" and age==5)),60)
    t=key[1]
    s.verify.verify(book,t,cap,sc,tx,t+age)


def diagnostic(book,key,x,models):
    outcomes={}
    logs={}
    for name in (*POLICIES,"continue"):
        log=[]
        tx=s.q.order(book,key[1]//5,o.f.TICKET,"normal",policy(name,key,x,models,log),False)
        check(book,key,o.f.TICKET,"normal",tx,name,log)
        outcomes[name]=tx
        logs[name]=log
    tx=outcomes["learned"]
    for row in outcomes.values():
        m.check((tx is None)==(row is None) and (not row or tx.paid==row.paid and tx.qty==row.qty),
                "Mismatched inventory")
    steps=logs["learned"]
    if steps:
        m.check(steps[0][0]==5 and steps[0]==logs["continue"][0],"Counterfactual mismatch")
        delta,p,base=steps[0][1:]
        actual=(outcomes["five"].net-outcomes["continue"].net)/tx.paid
    else:
        delta=p=base=actual=None
    return (*key,tx.paid if tx else 0.,*(v.net if v else 0. for v in outcomes.values()),
            len(steps),tx.trigger-key[1] if tx else -1,delta,p,base,actual)


def replay(events,x,models,early,files,skip=None):
    accounts={(w,sc,entry,name):s.q.Account(entry+"_"+name,sc,diagnostics=False,
              excluded=() if skip is None else skip[w,sc,entry,name])
              for w in WINDOWS for sc in SC for entry,name in ARMS}
    blank=np.zeros((o.N,8))
    details=[]
    for day in TEST:
        group=events.get(day,{})
        books={}
        def market(k):
            if k not in books:
                asset=m.ASSETS[k]
                if day in ref.b.OLD:
                    file=f.path(day,asset)
                    books[k]=f.tape.read(file,day,asset,early[file.name])
                else:
                    books[k]=s.sim.tape.read(day,asset,files)
            return books[k]
        if skip is None:
            for t,k in sorted(set(group.values())):
                details.append(diagnostic(market(k),(day,t,m.ASSETS[k]),x,models))
        for entry,name in ARMS:
            proposal=group.get(entry)
            score=blank.copy()
            key=None
            if proposal:
                t,k=proposal
                score[t//5,k]=1.
                key=(day,t,m.ASSETS[k])
            for w in ("combined","old_usdc" if day in ref.b.OLD else "prints"):
                for sc in SC:
                    acc=accounts[w,sc,entry,name]
                    n,offset=len(acc.orders),len(acc.ledger)
                    log=[]
                    act=policy(name,key,x,models,log)
                    acc.day(day,score,blank,blank,market,lambda k,t,state:act(t,state))
                    for _,at,asset,_,_,_,cap,filled,_ in acc.orders[n:]:
                        tx=acc.ledger[-1][-1] if len(acc.ledger)>offset else None
                        m.check(filled==(tx is not None) and (day,at,asset)==key,"Order mismatch")
                        check(market(m.ASSETS.index(asset)),key,cap,sc,tx,name,log)
    return accounts,details
