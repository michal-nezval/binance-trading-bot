"""Cross-asset transfer of one fixed shock strategy. Each basket stands alone at entry."""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import signals143 as prior
import source145 as s
from source145 import m,ROOT,DAYS,MONTHS,load

p=prior.p


def version():
    return dict(s.version(),**{k:m.digest(m.BASE/k) for k in ("signals145.py","reports/transfer145/selection.json",
        "reports/transfer145/months.json","reports/hour143/signals.json","signals143.py","train143.py",
        "liquidate134.py","paths134.py","tape71.py","fills141.py","execution135.py","size111.py",
        "reports/tape95/manifest.json","reports/tape100/manifest.json")})


def earliest(g):
    return min(g,key=lambda name:(g[name][0],name!="original")) if g else None


def independent(day):
    for t in range(20,min(len(day),1335)+1,5):
        old=day[t-16,:,3]
        now=day[t-1,:,3]
        eligible=[k for k in range(8) if now[k]<=old[k]*.97 and
                  sum(day[t-20:t-15,k,5])>0 and sum(day[t-5:t,k,5])>0]
        if len(eligible)>=4:
            return t,min(eligible,key=lambda j:now[j]/old[j])


def run():
    code=version()
    assets=s.selection()
    meta=load(ROOT/"months.json")
    records={(r["asset"],r["day"]):r for r in meta["records"]}
    m.check(meta["selection"]==code["reports/transfer145/selection.json"] and len(records)==len(MONTHS)*8,
            "Incomplete month manifest")
    original,_=prior.read()
    rows=[]
    features=[]
    calendar=[]
    for month in MONTHS:
        blocks=[]
        for asset in assets:
            record,raw=s.bars(asset,month)
            m.check(record==records[asset,month],"Different archive")
            blocks.append(raw)
        panel=np.stack(blocks,axis=2)
        days=[d for d in DAYS if d.startswith(month)]
        for d,day in zip(days,panel,strict=True):
            calendar.append(d)
            selected=prior.f.first(day,3,15)
            m.check(selected==independent(day),"Clock or rank mismatch")
            g={}
            if "fast" in original.get(d,{}):
                g["original"]=original[d]["fast"]
            if selected:
                t,k=selected
                m.check(prior.f.first(day[:t],3,15)==selected and prior.f.first(day[:t-1],3,15) is None,
                        "Lookahead")
                g["new"]=t,assets[k]
                for age in p.AGES:
                    features.append((d,t,assets[k],age,*p.features(day[:t+age],t,k)))
            for name,(t,asset) in g.items():
                rows.append((d,name,t,asset,int(name==earliest(g))))
    m.check(tuple(calendar)==DAYS and code==version(),"Bad calendar")
    m.save_csv(ROOT/"signals.csv","day basket minute asset earliest",rows)
    m.save_csv(ROOT/"features.csv","day minute asset age "+" ".join(p.NAMES),features)
    info=dict(code=code,assets=assets,days=len(calendar),files={k:m.digest(ROOT/k) for k in ("signals.csv","features.csv")})
    m.atomic(ROOT/"signals.json",json.dumps(info,indent=2))
    events,_=read()
    print("new",len(jobs(events)),"original",sum("original" in g for g in events.values()),
          "new only",sum("original" not in g for g in events.values()),"combined",len(events))


def read():
    info=load(ROOT/"signals.json")
    m.check(info["code"]==version() and all(v==m.digest(ROOT/k) for k,v in info["files"].items()),
            "Changed features")
    events={}
    x={}
    with (ROOT/"signals.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            d=r["day"]
            g=events.setdefault(d,{})
            m.check(d in DAYS and r["basket"] not in g,"Unverified entry")
            g[r["basket"]]=int(r["minute"]),r["asset"]
    with (ROOT/"features.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            key=r["day"],int(r["minute"]),r["asset"],int(r["age"])
            x[key]=np.asarray([float(r[k]) for k in p.NAMES])
    m.check(len(x)==len(jobs(events))*len(p.AGES),"Incomplete paths")
    return events,x


def jobs(events):
    return sorted((g["new"][1],d) for d,g in events.items() if "new" in g)


def download():
    events,_=read()
    tasks=jobs(events)
    m.check(len(tasks)<=len(DAYS) and all(k in load(ROOT/"selection.json")["assets"] for k,d in tasks),
            "Wrong symbol")
    with ThreadPoolExecutor(max_workers=3) as pool:
        records=list(pool.map(lambda job:s.fetch(*job,"trades",True)[0],tasks))
    m.atomic(ROOT/"archives.json",json.dumps(dict(source=m.digest(ROOT/"signals.json"),records=records),indent=2))
    print(len(records),sum(r["size"] for r in records))


if __name__=="__main__":
    m.lower_priority()
    parser=argparse.ArgumentParser()
    parser.add_argument("step",choices=("signals","trades"))
    (run if parser.parse_args().step=="signals" else download)()
