"""An isolated dislocation as an alternative to widespread selling. Decisions use closed bars."""
import json
import numpy as np
import wave138 as w
import shadow139 as sale
from wave138 import h,m,a,e,WINDOWS,DAYS
from score132 import schedule

ROOT=m.BASE/"reports/isolated140"
ARMS=("isolated","btc","shock","either","isolated_ml","shock_ml","either_ml")


def version():
    return dict(w.b.version(),**{k:m.digest(m.BASE/k) for k in ("plan140.json","isolated140.py","wave138.py",
        "score132.py","reports/breadth132/signals.json","shadow139.py","paths134.py","liquidate134.py",
        "reports/paths134/fit.json","reports/size135/result.json","reports/size135/audit.json",
        "reports/tape100/manifest.json","reports/tape95/manifest.json","execution135.py","size111.py",
        "capacity111.py","execution108.py","check108.py","tape100.py","tape95.py","performance95.py")})


def pick(x):
    count=min(267,len(x)//5)
    if count<4:
        return None
    bars=x[:count*5].reshape(count,5,8,8)
    close=bars[:,-1,:,3]
    active=(bars[:,:,:,5].sum(1)>0).all(1)
    ret=close[3:]/close[:-3]-1
    # The median of the seven peers is the fifth order statistic for the
    # lowest four coins. A positive gap of 2 pp is impossible above it.
    gap=np.sort(ret,axis=1)[:,4,None]-ret
    flow=bars[:,:,:,5].sum(1)
    total=flow[1:-2]+flow[2:-1]+flow[3:]
    valid=active[3:]&active[:-3]&((close[3:]<=.99*close[:-3]).sum(1)<4)
    eligible=valid[:,None]&(close[3:]<=.98*close[:-3])&(gap>=.02-1e-12)&(total>=50000)
    idx=np.flatnonzero(eligible.any(1))
    if not len(idx):
        return None
    j=int(idx[0])
    k=int(np.argmax(np.where(eligible[j],gap[j],-np.inf)))
    return (j+4)*5,k


def verify(x,pick_at):
    # Independent first passage with a median excluding the candidate itself.
    for t in range(20,min(len(x),1335)+1,5):
        if not (np.all(x[t-5:t,:,5].sum(0)>0) and np.all(x[t-20:t-15,:,5].sum(0)>0)):
            continue
        p,q=x[t-1,:,3],x[t-16,:,3]
        if sum(p<=q*.99)>=4:
            continue
        change=p/q-1
        found=[]
        for k in np.flatnonzero(p<=q*.98):
            gap=np.median(np.delete(change,k))-change[k]
            if gap>=.02-1e-12 and sum(x[t-15:t,k,5])>=50000:
                found.append((-gap,int(k)))
        if found:
            m.check((t,min(found)[1])==pick_at,"Wrong first isolated event")
            return
    m.check(pick_at is None,"Unexpected isolated event")


def calendar(single,broad):
    g={}
    if single:
        g["isolated"]=single
        g["btc"]=single[0],0
    if broad:
        g["shock"]=broad
    if single or broad:
        g["either"]=broad if broad and (not single or broad[0]<=single[0]) else single
    return g


def prepare():
    data=a.ready94.load(h.archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    frozen=schedule()
    events={}
    x={}
    rows=[]
    for month in sorted(set(d[:7] for d in DAYS)):
        days=[d for d in h.DAYS if d[:7]==month]
        panel=h.load_month(month,days,data,verified)
        for day,raw in zip(days,panel,strict=True):
            if day not in DAYS:
                continue
            single=pick(raw)
            verify(raw,single)
            broad=frozen.get(day,{}).get("broad3")
            g=events[day]=calendar(single,broad)
            for name in ("isolated","shock"):
                if name not in g:
                    continue
                t,k=g[name]
                if name=="isolated":
                    m.check(pick(raw[:t])==single and pick(raw[:t-1]) is None,"Future data")
                m.check(not (single and broad and single[0]==broad[0]),"Conflicting breadth")
                change=raw[t-1,:,3]/raw[t-16,:,3]-1
                rows.append((day,name,t,m.ASSETS[k],change[k],np.median(np.delete(change,k))-change[k],
                             raw[t-15:t,k,5].sum(),int("shock" in g)))
                x.update(sale.features(raw,(day,t,m.ASSETS[k])))
    m.check(tuple(events)==tuple(DAYS) and len(events)==539 and sum("shock" in g for g in events.values())==20,
            "Calendar mismatch")
    ROOT.mkdir(exist_ok=True,parents=True)
    path=ROOT/"signals.csv"
    m.save_csv(path,"day family minute asset change gap turnover shock_day",rows)
    info=dict(code=version(),sha=m.digest(path),signals=len(rows),separate=sum("isolated" in g and
              "shock" not in g for g in events.values()))
    m.atomic(ROOT/"signals.json",json.dumps(info,indent=2))
    print("isolated",len(rows)-20,"independent",info["separate"],flush=True)
    return events,x


if __name__=="__main__":
    m.lower_priority()
    prepare()
