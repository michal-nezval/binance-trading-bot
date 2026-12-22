"""Earlier dates for the unchanged 129 repeat hypothesis."""
import csv
import json
from collections import defaultdict
import numpy as np
import history119 as h
import repeat129 as repeat
import archives122 as src
from repeat129 import s,SCENARIOS
from score129 import m,a,o,c

ROOT=m.BASE/"reports/confirm130"
DAYS=tuple(h.DAYS[28:])
END=DAYS.index(c.DAYS[0])
OLD=DAYS[:END]
ARMS=("repeat","front","original")
WINDOWS=dict(older=OLD,development=DAYS[END:],combined=DAYS)


def version():
    return dict(s.version(),**{k:m.digest(m.BASE/k) for k in ("plan130.json","history130.py","repeat129.py",
          "audit129.py","history119.py","archives122.py","source110.py","reports/shocks103/signals.json",
          "reports/catch129/repeat.json","reports/catch129/result.json","reports/catch129/audit.json")})


def evidence():
    ref=a.ready94.load(c.ROOT/"result.json")
    audit=a.ready94.load(c.ROOT/"audit.json")
    extra=a.ready94.load(c.ROOT/"repeat.json")
    m.check(ref["code"]==s.version() and audit["source"]==m.digest(c.ROOT/"result.json") and
        audit["code"]==m.digest(m.BASE/"audit129.py") and extra["code"]==m.digest(m.BASE/"repeat129.py")
        and extra["audit"]==m.digest(c.ROOT/"audit.json") and extra["sha"]==m.digest(c.ROOT/"repeat_orders.csv")
        and tuple(c.DAYS)==DAYS[END:] and (OLD[0],OLD[-1])==("2024-04-29","2025-07-25"),"Wrong prior")
    return ref,extra


def panel():
    files=a.ready94.load(h.archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    chunks=[]
    for month in sorted({day[:7] for day in h.DAYS if day<=OLD[-1]}):
        days=[day for day in h.DAYS if day[:7]==month]
        raw=h.load_month(month,days,files,verified).reshape(len(days),288,5,8,8)
        chunks.append(np.stack((raw[:,:,:, :,1].max(2),raw[:,:,-1,:,3],raw[:,:,:,:,5].sum(2)),axis=-1))
    return np.concatenate(chunks)[:28+END]


def jobs(rows):
    tasks=set()
    for row in rows:
        day=row["day"]
        m.check(day in OLD and row["lag"] in m.ASSETS[2:] and row["front"] in m.ASSETS[2:],"Unknown instrument")
        if day>=a.DAYS[0]:
            continue
        tasks.add((day,row["lag"]))
        if int(row["repeat"]):
            tasks.add((day,row["front"]))
    return sorted(tasks)


def read():
    info=a.ready94.load(ROOT/"signals.json")
    m.check(info["code"]==version() and info["sha"]==m.digest(ROOT/"signals.csv"),"Changed schedule")
    with (ROOT/"signals.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def run():
    code=version()
    evidence()
    p=panel()
    m.check(len(p)==28+END and len(OLD)==453,"Window mismatch")
    rows=[]
    for i,day in enumerate(OLD,28):
        beta,support=c.betas(p[i-28:i])
        _,proposals=c.detect(p[i],beta)
        items=[]
        for t,roles,move,gap in proposals:
            lag,front=roles[:2]
            items.append(dict(day=day,minute=t*5,lag=m.ASSETS[lag],front=m.ASSETS[front],
                    beta=beta[lag-2],gap=gap[lag-2]))
        times={row["minute"] for row in repeat.repeated(items)}
        for row in items:
            rows.append(dict(**row,repeat=int(row["minute"] in times)))
    ROOT.mkdir(exist_ok=True,parents=True)
    file=ROOT/"signals.csv"
    m.save_csv(file,"day minute lag front beta gap repeat",[tuple(row.values()) for row in rows])
    tasks=jobs(rows)
    info=dict(code=code,sha=m.digest(file),events=len(rows),repeats=sum(r["repeat"] for r in rows),
              days=len({r["day"] for r in rows if r["repeat"]}),archives=len(tasks))
    m.check(version()==code,"Mixed input versions")
    m.atomic(ROOT/"signals.json",json.dumps(info,indent=2))
    print(len(rows),info["repeats"],info["days"],len(tasks),"missing",sum(not src.path(*k).exists() for k in tasks))


if __name__=="__main__":
    m.lower_priority()
    run()
