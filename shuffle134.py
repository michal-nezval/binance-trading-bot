"""Post hoc timing diagnostic, conditional on the observed distribution of liquidation ages."""
import json
import numpy as np
from score134 import ROOT,r,m,a,s,l,WINDOWS,SC
from replay134 import f,o,ref

REPS=10000


def compare(payoff,age_ids,seed):
    n=len(age_ids)
    rng=np.random.default_rng(seed)
    row=np.arange(n)
    chosen=payoff[row,age_ids].sum()
    perm=rng.permuted(np.broadcast_to(age_ids,(REPS,n)),axis=1)
    shuffled=payoff[row,perm].sum(1)
    return dict(n=n,learned=float(chosen),average=float(shuffled.mean()),low=float(np.quantile(shuffled,.025)),
                high=float(np.quantile(shuffled,.975)),at_least=float((1+(shuffled>=chosen).sum())/(REPS+1)),
                gain=float(chosen-shuffled.mean()))


def run():
    path=ROOT/"audit.json"
    m.check(a.ready94.load(path)["source"]==m.digest(ROOT/"result.json"),"Invalid audit")
    result=a.ready94.load(ROOT/"result.json")
    m.check(result["files"]["orders.csv"]==m.digest(ROOT/"orders.csv"),"Changed trades")
    data=l.read("orders.csv")
    early,files=f.manifest(),s.sim.tape.manifest()
    out={}
    rows=[]
    for j,sc in enumerate(SC):
        trades=[v for v in data if (v["window"],v["scenario"],v["entry"],v["rule"],v["sample"],v["filled"])==
                ("combined",sc,"broad3","learned","standard","True")]
        ages=sorted(set([5,10,15,60]+[int(t["age"]) for t in trades]))
        ids=np.array([ages.index(int(t["age"])) for t in trades])
        table=np.empty((len(trades),len(ages)))
        for i,v in enumerate(trades):
            day,asset=v["day"],v["asset"]
            at,cap=int(v["minute"]),float(v["cap"])
            if day in ref.b.OLD:
                file=f.path(day,asset)
                book=f.tape.read(file,day,asset,early[file.name])
            else:
                book=s.sim.tape.read(day,asset,files)
            for k,age in enumerate(ages):
                def sell(slot,state):
                    return (1. if slot*5-at>=age else -1.,.5,.5)
                tx=s.q.order(book,at//5,cap,sc,sell,False)
                s.verify.verify(book,at,cap,sc,tx,at+age)
                m.check(tx is not None and not tx.left,"Missing purchase")
                table[i,k]=tx.net
                rows.append((sc,day,asset,at,cap,age,age==int(v["age"]),tx.net))
            m.check(abs(table[i,ids[i]]-float(v["net"]))<1e-8,"Cannot reproduce actual timing")
        periods={}
        for p,(name,days) in enumerate(WINDOWS.items()):
            take=np.array([t["day"] in days for t in trades])
            sub=table[take]
            scores=compare(sub,ids[take],134000+j*10+p)
            scores["fixed"]={str(t):float(sub[:,ages.index(t)].sum()) for t in (5,10,15,60)}
            periods[name]=scores
        out[sc]=periods
        print(sc,periods["combined"],periods["prints"]["gain"])
    csv=ROOT/"alternatives.csv"
    m.save_csv(csv,"scenario day asset minute cap age chosen net",rows)
    m.atomic(ROOT/"shuffle.json",json.dumps(dict(results=out,repeats=REPS,sha=m.digest(csv),
             source=m.digest(path),code=m.digest(m.BASE/"shuffle134.py")),indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
