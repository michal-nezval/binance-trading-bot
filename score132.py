"""Paired threshold contrasts. Decompose differences only after simulating both policies."""
from collections import defaultdict
import json
import numpy as np
import breadth132 as b
import tape132 as f
import score129 as s
from breadth132 import ROOT,WINDOWS,ARMS,DAYS,m,a,o

SC=o.SCENARIOS
OUTLIER="2025-10-10"
PAIRS=(("broad2","loose2"),("broad3","loose3"),("broad3","broad2"))


def version():
    return dict(f.version(),**{k:m.digest(m.BASE/k) for k in ("score132.py","reports/breadth132/tapes.json",
        "account95.py","score129.py","replay123.py","check108.py","tape100.py","performance95.py","positions95.py")})


def schedule():
    events=defaultdict(dict)
    for row in b.read():
        day,arm=row["day"],row["arm"]
        m.check(day in DAYS and arm in ARMS and arm not in events[day],"Wrong calendar")
        events[day][arm]=(int(row["minute"]),m.ASSETS.index(row["asset"]))
    return events


def replay(events,early,files,skip=None):
    accounts={(w,sc,arm):s.q.Account(arm,sc,diagnostics=False,excluded=() if skip is None else skip[w,sc,arm])
              for w in WINDOWS for sc in SC for arm in ARMS}
    independent={}
    blank=np.zeros((o.N,8))
    for day in DAYS:
        books={}
        def market(k):
            if k not in books:
                asset=m.ASSETS[k]
                if day in b.OLD:
                    file=f.path(day,asset)
                    books[k]=f.tape.read(file,day,asset,early[file.name])
                else:
                    books[k]=s.sim.tape.read(day,asset,files)
            return books[k]
        for arm in ARMS:
            proposal=events.get(day,{}).get(arm)
            score=blank.copy()
            if proposal:
                t,k=proposal
                score[t//5,k]=1.
                if skip is None:
                    tx=s.q.order(market(k),t//5,o.f.TICKET,"normal",s.hold,False)
                    s.verify.verify(market(k),t,o.f.TICKET,"normal",tx,t+60)
                    independent[day,arm]=(t,m.ASSETS[k],bool(tx),tx.paid if tx else 0.,tx.net if tx else 0.)
            for w in ("combined","old_usdc" if day in b.OLD else "prints"):
                for sc in SC:
                    acc=accounts[w,sc,arm]
                    n,offset=len(acc.orders),len(acc.ledger)
                    acc.day(day,score,blank,blank,market,lambda k,t,state:s.hold(t,state))
                    for _,at,asset,_,_,_,cap,filled,_ in acc.orders[n:]:
                        tx=acc.ledger[-1][-1] if len(acc.ledger)>offset else None
                        m.check(filled==(tx is not None) and (at,m.ASSETS.index(asset))==proposal,"Order mismatch")
                        s.verify.verify(market(m.ASSETS.index(asset)),at,cap,sc,tx,at+60)
    return accounts,independent


def attribute(days,values,strict,loose):
    out={k:dict(days=0,strict=0.,loose=0.,delta=0.) for k in ("same","later","skipped")}
    for d in days:
        x=values.get((d,strict))
        y=values.get((d,loose))
        m.check(x is None or y is not None and x[0]>=y[0],"Bad timing")
        if y is None:
            continue
        label="skipped" if x is None else "same" if x[0]==y[0] else "later"
        if label=="same":
            m.check(x==y,"Different outcome at same clock")
        rec=out[label]
        rec["days"]+=1
        rec["strict"]+=x[-1] if x else 0.
        rec["loose"]+=y[-1]
        rec["delta"]=rec["strict"]-rec["loose"]
    return out


def bounds(p):
    z=s.bootstrap(p["broad2"],p["loose2"])
    z["vs_loose2"]=z.pop("vs_price")
    z["vs_broad3"]=s.bootstrap(p["broad2"],p["broad3"])["vs_price"]
    z["breadth3"]=s.bootstrap(p["broad3"],p["loose3"])["vs_price"]
    z["interaction"]=s.bootstrap(p["broad3"]-p["loose3"],p["broad2"]-p["loose2"])["vs_price"]
    return z


def run():
    code=version()
    root=m.BASE/"reports/shocks104"
    m.check(a.ready94.load(root/"audit.json")["source"]==m.digest(root/"result.json"),"104 audit")
    ref=a.ready94.load(root/"result.json")["groups"]
    inputs=schedule(),f.manifest(),s.sim.tape.manifest()
    full,values=replay(*inputs)
    skip={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in full.items()}
    alt,_=replay(*inputs,skip=skip)
    no_oct,_=replay(*inputs,skip={k:(OUTLIER,) for k in full})
    passed=True
    periods={}
    orders=[]
    daily=[]
    for w,days in WINDOWS.items():
        attr={x+"_vs_"+y:attribute(days,values,x,y) for x,y in PAIRS}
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
                    if arm=="broad3":
                        old=ref[w][sc]["arms"]["immediate"][tag]
                        m.check(all(v==old[k] for k,v in stats.items()),"104 replication")
                    if arm=="broad2":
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
                passed=passed and all(ci[k]["low"]>0 for k in ("vs_cash","vs_broad3","vs_loose2"))
            scenarios[sc]=dict(arms=arms,bounds=ci)
            print(w,sc,[(k,round(v["standard"]["net"],2),round(v["ex3"]["net"],2)) for k,v in arms.items()],flush=True)
        periods[w]=dict(attribution=attr,scenarios=scenarios)
    m.save_csv(ROOT/"events.csv","day arm minute asset filled paid net",[(*k,*v) for k,v in values.items()])
    m.save_csv(ROOT/"orders.csv","window scenario arm sample day minute asset cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","window scenario arm sample day net",daily)
    m.check(code==version(),"Changed evidence")
    out=dict(code=code,periods=periods,passed=passed,files={k:m.digest(ROOT/k) for k in ("events.csv","orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
