"""One record per observable condition and five-minute boundary. Never backfill skipped signals."""
import csv
import json
from collections import defaultdict
import numpy as np
import score143 as z
from score143 import f,p,e,LOAD,WINDOWS,m

ROOT=m.BASE/"reports/repeat144"


def version():
    return dict(z.version(),**{k:m.digest(m.BASE/k) for k in ("stream144.py","plan144.json",
          "reports/hour143/result.json","reports/hour143/audit.json")})


def stream(raw,lag):
    m.check(lag in (15,60),"Unknown clock")
    n=min(len(raw)//5,267)
    length=lag//5
    if n<=length:
        return []
    bars=raw[:5*n].reshape(n,5,8,8)
    close=bars[:,-1,:,3]
    traded=bars[:,:,:,5].sum(1)>0
    ok=(close[length:]<=.97*close[:-length])&traded[length:]&traded[:-length]
    idx=np.flatnonzero(ok.sum(1)>=4)
    output=[]
    for j in idx:
        t=int(j+length+1)*5
        k=int(np.argmin(np.where(ok[j],close[j+length]/close[j],np.inf)))
        output.append((t,m.ASSETS[k],not output or output[-1][0]!=t-5))
    return output


def run():
    code=version()
    data=LOAD(f.FILES)["archives"]
    verified=p.a.panel.verified()
    prior,x=z.s.read()
    rows=[]
    features=[]
    for month in sorted(set(d[:7] for d in p.TEST)):
        days=[d for d in p.TEST if d[:7]==month]
        panel=p.b.h.load_month(month,days,data,verified)
        for day,raw in zip(days,panel,strict=True):
            for family,lag in (("fast",15),("slow",60)):
                events=stream(raw,lag)
                m.check((events[0][:2] if events else None)==prior.get(day,{}).get(family),"Different first trigger")
                for i,(t,asset,fresh) in enumerate(events):
                    check=z.s.select(raw[t-lag-5:t],lag)
                    m.check(check==(lag+5,asset),"Trailing clock changed")
                    rows.append((day,family,t,asset,int(fresh),int(i==0)))
                    for age in p.AGES:
                        values=f.features(raw[:t+age],t,m.ASSETS.index(asset),lag)
                        if not i:
                            np.testing.assert_array_equal(values,x[family][day,t,asset,age])
                        features.append((day,family,t,asset,age,*values))
    ROOT.mkdir(exist_ok=True,parents=True)
    m.save_csv(ROOT/"signals.csv","day family minute asset fresh first",rows)
    m.save_csv(ROOT/"features.csv","day family minute asset age "+" ".join(p.NAMES),features)
    info=dict(code=code,files={k:m.digest(ROOT/k) for k in ("signals.csv","features.csv")})
    m.check(version()==code,"Changed sources")
    m.atomic(ROOT/"signals.json",json.dumps(info,indent=2))
    events,_=read()
    tasks=jobs(events)
    print("events",len(rows),"days",len(events),"jobs",len(tasks),"missing",
          sum(not z.s.src.path(*k).exists() for k in tasks))
    for family in ("fast","slow"):
        group=[r for r in rows if r[1]==family]
        print(family,len(group),sum(r[4] for r in group),sum(r[5] for r in group))


def jobs(events):
    return sorted({(d,asset) for d,g in events.items() if d in WINDOWS["old_usdc"]
                   for t,family,asset,fresh,first in g})


def read():
    info=LOAD(ROOT/"signals.json")
    m.check(info["code"]==version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad schedule")
    events=defaultdict(list)
    x={"fast":{},"slow":{}}
    with (ROOT/"signals.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            events[r["day"]].append((int(r["minute"]),r["family"],r["asset"],bool(int(r["fresh"])),bool(int(r["first"]))))
    for g in events.values():
        g.sort()
        m.check(len(g)==len({r[:2] for r in g}),"Duplicate trigger")
    with (ROOT/"features.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            x[r["family"]][r["day"],int(r["minute"]),r["asset"],int(r["age"])]=np.array([float(r[k]) for k in p.NAMES])
    m.check(sum(map(len,x.values()))==sum(map(len,events.values()))*len(p.AGES),"Incomplete prices")
    return dict(events),x


if __name__=="__main__":
    m.lower_priority()
    run()
