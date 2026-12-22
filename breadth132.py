"""One attempt per rule and day. Simultaneous losses versus an isolated extreme."""
import csv
import json
import numpy as np
import history119 as h
import archives122 as src
from score129 import a,m,o

ROOT=m.BASE/"reports/breadth132"
DAYS=h.DAYS
OLD=DAYS[:-len(a.DAYS)]
WINDOWS=dict(old_usdc=OLD,prints=a.DAYS,combined=DAYS)
ARMS=("broad2","loose2","broad3","loose3")


def version():
    return dict(h.version(),**{k:m.digest(m.BASE/k) for k in ("plan132.json","breadth132.py",
        "reports/events107/inventory.json","reports/events107/events.csv","reports/shocks104/result.json",
        "reports/shocks104/audit.json","events107.py","archives122.py","source110.py")})


def pick(x):
    m.check(x.shape==(1440,8,8),"Missing candles")
    bars=x[:1335].reshape(267,5,8,8)
    close=bars[:,-1,:,3]
    traded=bars[:,:,:,5].sum(1)>0
    active=traded[3:]&traded[:-3]
    ratio=np.where(active,close[3:]/close[:-3],np.inf)
    worst=ratio.argmin(1)
    count={i:((close[3:]<=close[:-3]*(1-i/100))&active).sum(1) for i in (1,2,3)}
    out={}
    for arm in ARMS:
        level=int(arm[-1])
        threshold=level if arm.startswith("broad") else 1
        found=np.flatnonzero((count[level]>=1)&(count[threshold]>=4))
        if len(found):
            j=found[0]
            k=worst[j]
            out[arm]=(int(5*(j+4)),m.ASSETS[k],float(ratio[j,k]-1),*(int(count[v][j]) for v in (1,2,3)))
    return out


def rows(name):
    with (ROOT/name).open(newline="") as stream:
        return list(csv.DictReader(stream))


def jobs(events):
    return sorted({(r["day"],r["asset"]) for r in events if r["day"] in OLD})


def read():
    info=a.ready94.load(ROOT/"signals.json")
    m.check(info["code"]==version() and info["sha"]==m.digest(ROOT/"signals.csv"),"Changed schedule")
    return rows("signals.csv")


def run():
    code=version()
    root=m.BASE/"reports/events107"
    meta=a.ready94.load(root/"inventory.json")
    m.check(meta["script"]==code["events107.py"] and meta["digest"]==code["reports/events107/events.csv"]
        and meta["source"]==code["reports/shocks103/signals.json"] and len(OLD)==454 and
        tuple(DAYS)==OLD+tuple(a.DAYS),"Calendar")
    with (root/"events.csv").open(newline="") as stream:
        prior={(r["day"],"broad"+r["level"]):r for r in csv.DictReader(stream) if int(r["level"])>=2}
    files=a.ready94.load(h.archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    records=[]
    for month in sorted(set(d[:7] for d in DAYS)):
        days=[d for d in DAYS if d[:7]==month]
        panel=h.load_month(month,days,files,verified)
        for day,x in zip(days,panel,strict=True):
            for arm,values in pick(x).items():
                if arm.startswith("broad"):
                    old=prior.pop((day,arm))
                    m.check((int(old["minute"]),old["asset"],float(old["change"]),int(old["breadth"]))==
                            (*values[:3],values[2+int(arm[-1])]),"107 mismatch")
                records.append((day,arm,*values))
    m.check(not prior and code==version(),"Missing days")
    ROOT.mkdir(exist_ok=True,parents=True)
    file=ROOT/"signals.csv"
    m.save_csv(file,"day arm minute asset change n1 n2 n3",records)
    tasks=jobs(rows("signals.csv"))
    counts={arm:sum(r[1]==arm for r in records) for arm in ARMS}
    m.atomic(ROOT/"signals.json",json.dumps(dict(code=code,sha=m.digest(file),counts=counts,archives=len(tasks)),indent=2))
    print(counts,len(tasks),"needed,",sum(not src.path(*k).exists() for k in tasks),"missing")


if __name__=="__main__":
    m.lower_priority()
    run()
