"""Identify both clocks before consulting any transaction archive."""
import csv
import json
import numpy as np
import train143 as f
import archives122 as src
import execution135 as e
from train143 import m,p,a,LOAD,ROOT

WINDOWS=e.prior.WINDOWS


def version():
    return dict(f.version(),**{k:m.digest(m.BASE/k) for k in ("signals143.py","archives122.py","source110.py",
       "reports/breadth132/signals.json","reports/tape100/manifest.json","reports/tape95/manifest.json")})


def choose(fast,slow):
    if fast and (not slow or fast[0]<=slow[0]):
        return "fast"
    return "slow" if slow else None


def select(raw,lag):
    entry=f.first(raw,3,lag)
    if entry:
        t,k=entry
        m.check(f.first(raw[:t],3,lag)==entry and f.first(raw[:t-1],3,lag) is None,"Future data")
        c=raw[t-1,:,3]/raw[t-lag-1,:,3]
        end=raw[t-5:t,:,5].sum(0)>0
        start=raw[t-5-lag:t-lag,:,5].sum(0)>0
        names=[j for j in range(len(c)) if start[j] and end[j] and raw[t-1,j,3]<=.97*raw[t-lag-1,j,3]]
        m.check(len(names)>=4 and k==min(names,key=lambda j:c[j]),"Bad rank")
        return t,m.ASSETS[k]


def run():
    code=version()
    data=LOAD(f.FILES)["archives"]
    verified=a.panel.verified()
    frozen=p.schedule()
    rows=[]
    features=[]
    for month in sorted(set(d[:7] for d in p.TEST)):
        days=[d for d in p.TEST if d[:7]==month]
        panel=p.b.h.load_month(month,days,data,verified)
        for day,raw in zip(days,panel,strict=True):
            fast,slow=select(raw,15),select(raw,60)
            prior=frozen.get(day,{}).get("broad3")
            m.check(fast==((prior[0],m.ASSETS[prior[1]]) if prior else None),"Fast control changed")
            for name,signal in (("fast",fast),("slow",slow)):
                if not signal:
                    continue
                t,asset=signal
                k=m.ASSETS.index(asset)
                rows.append((day,name,t,asset,int(name==choose(fast,slow))))
                for age in p.AGES:
                    prefix=raw[:t+age]
                    x=f.features(prefix,t,k,15 if name=="fast" else 60)
                    if name=="fast":
                        np.testing.assert_array_equal(x,p.features(prefix,t,k))
                    features.append((day,name,t,asset,age,*x))
    ROOT.mkdir(exist_ok=True,parents=True)
    m.save_csv(ROOT/"signals.csv","day name minute asset earliest",rows)
    m.save_csv(ROOT/"features.csv","day name minute asset age "+" ".join(p.NAMES),features)
    info=dict(code=code,files={k:m.digest(ROOT/k) for k in ("signals.csv","features.csv")})
    m.check(code==version() and sum(r[1]=="fast" for r in rows)==55,"Different calendar")
    m.atomic(ROOT/"signals.json",json.dumps(info,indent=2))
    events,_=read()
    jobs=requests(events)
    print("slow",len(rows)-55,"total days",len(events),"jobs",len(jobs),
          "missing",sum(not src.path(*k).exists() for k in jobs))


def requests(events):
    return sorted({(d,asset) for d,g in events.items() if d in WINDOWS["old_usdc"]
                   for t,asset in g.values()})


def read():
    info=LOAD(ROOT/"signals.json")
    m.check(info["code"]==version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Altered signals")
    events={}
    x={"fast":{},"slow":{}}
    with (ROOT/"signals.csv").open(newline="") as stream:
        for r in csv.DictReader(stream):
            d=r["day"]
            g=events.setdefault(d,{})
            m.check(d in p.TEST and r["name"] not in g,"Duplicate signal")
            g[r["name"]]=int(r["minute"]),r["asset"]
    with (ROOT/"features.csv").open(newline="") as stream:
        for r in csv.DictReader(stream):
            d,name=r["day"],r["name"]
            t,k=events[d][name]
            m.check((t,k)==(int(r["minute"]),r["asset"]),"Wrong feature")
            x[name][d,t,k,int(r["age"])]=np.array([float(r[k]) for k in p.NAMES])
    for name in x:
        m.check(len(x[name])==len(p.AGES)*sum(name in g for g in events.values()),"Missing paths")
    return events,x


if __name__=="__main__":
    m.lower_priority()
    run()
