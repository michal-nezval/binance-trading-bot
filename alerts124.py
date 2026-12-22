"""One observable distress event per historical 4h entry, independently of the eventual exit."""
import json
import numpy as np
import seller123 as z
from seller123 import ROOT as PREV,a,u,o,m,d,K,H,pos,data

ROOT=m.BASE/"reports/alerts124"
STEP=o.f.STEP
DROP=np.float32(-o.f.PLAN["stop"]/2)
CHANGE=pos.STATE.index("price_change")
NAMES=z.NAMES+("remaining_hold_minutes",)


def version():
    return dict(z.version(),**{k:m.digest(m.BASE/k) for k in ("plan124.json","alerts124.py",
        "reports/seller123/audit.json","reports/seller123/result.json","reports/seller123/replay.json")})


def first(marks,price,qty,deadline):
    b=np.arange(K)
    t=b[:,None]+np.arange(1,H)
    denom=np.where(qty>0,price,1.)
    draw=(marks[t-1]/denom[:,None]-1).astype(np.float32)
    hit=(draw<=DROP)&(qty[:,None]>0)&(t*STEP<deadline[:,None])
    rows=b[hit.any(1)]
    return rows,rows+hit[rows].argmax(1)+1


def examples(marks,raw):
    s=o.SCENARIOS.index("normal")
    paid,px,qty,end=(raw[k][s,:K] for k in ("paid","price","qty","deadline"))
    b,t=first(marks,px,qty,end)
    age=t-b
    cap=b+H
    path=marks[np.minimum(b[:,None]+np.arange(H-1),t[:,None]-1)]
    state=pos.position(age,t,paid[b],qty[b],px[b],marks[t-1],path.max(1),path.min(1))
    m.check((state[:,CHANGE]<=DROP).all() and (end[b]>t*STEP).all(),"Not an open alert")
    # At exactly 23:30 the deadline alone cannot distinguish stop from close.
    stop=((end[b]<=cap*STEP)&(end[b]<o.f.END))|((cap*STEP==o.f.END)&
        (marks[cap-1]<=px[b]*(1-o.f.PLAN["stop"])))
    now,wait=(o.position(b,j) for j in (t,cap))
    net=raw["net"][s]
    fin=raw["finish"][s]
    y=np.column_stack((stop,paid[b],net[now],net[wait],fin[now],fin[wait]))
    m.check(np.isfinite(y).all() and (paid[b]>0).all(),"Missing settlement")
    return b,t,state,y


def features(fields,state,age):
    return np.ascontiguousarray(np.column_stack((fields,state,(H-age)*STEP)),dtype=np.float32)


def run():
    code=version()
    m.check(a.ready94.load(PREV/"audit.json")["source"]==m.digest(PREV/"result.json"),"Unverified replay")
    archive=data.Archive()
    entries=[]
    states=[]
    values=[]
    for di,day in enumerate(a.DAYS):
        for k in range(d.W):
            b,t,state,y=examples(archive.marks[di,k],archive.outcome(di,k))
            entries.append(np.column_stack((np.full_like(b,di),np.full_like(b,k),b,t)))
            states.append(state)
            values.append(y)
        if (di+1)%100==0:
            print("Loaded",di+1,flush=True)
    index=np.vstack(entries)
    day,k,b,t=index.T
    ix=data.index(day,t,k)
    fields=np.column_stack((archive.price[ix],archive.levels[ix]))[:,u.IDS]
    x=features(fields,np.vstack(states),t-b)
    y=np.vstack(values)
    m.check(x.shape==(len(y),len(NAMES)) and not np.isinf(x).any() and np.all(np.diff(day)>=0)
           and version()==code and a.verified()==archive.ready,"Bad examples")
    ROOT.mkdir(exist_ok=True,parents=True)
    sha=d.train95.save(ROOT/"examples.npz",index=index,fields=NAMES,x=x,y=y)
    m.atomic(ROOT/"examples.json",json.dumps(dict(sha=sha,code=code,ready=archive.ready,rows=len(x)),indent=2))
    print(len(x),int(y[:,0].sum()),flush=True)


def read():
    info=a.ready94.load(ROOT/"examples.json")
    path=ROOT/"examples.npz"
    m.check(info["sha"]==m.digest(path) and info["code"]==version() and info["ready"]==a.verified(),
            "Evidence changed")
    with np.load(path,allow_pickle=False) as src:
        m.check(tuple(src["fields"])==NAMES and src["x"].shape==(info["rows"],len(NAMES)),"Wrong axes")
        return src["index"],src["x"],src["y"]


if __name__=="__main__":
    m.lower_priority()
    run()
