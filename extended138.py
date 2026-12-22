"""Supplementary older history at exactly the same settings, separate from the primary study."""
import json
import numpy as np
import wave138 as w
from wave138 import b,h,m,a,impulse,follow,ARMS
import archives122 as src

ROOT=m.BASE/"reports/extended138"
DAYS=tuple(h.DAYS)
OLD=DAYS[:-len(w.DAYS)]
WINDOWS=dict(w.WINDOWS,older=OLD,extended=DAYS)


def version():
    return dict(w.version(),**{k:m.digest(m.BASE/k) for k in ("extension138.json","extended138.py","reports/wave138/signals.json")})


def jobs(events):
    return sorted({(d,m.ASSETS[k]) for d in OLD for t,k in events[d].values()})


def calendar(rows):
    events=w.read()
    original=w.schedule()
    for day in OLD:
        g={}
        if day in rows:
            row=rows[day]
            k=m.ASSETS.index(row["asset"])
            for arm in ("immediate","pullback","reclaim"):
                if int(row[arm])>0:
                    g[arm]=int(row[arm]),k
            if "reclaim" in g:
                g["btc"]=g["reclaim"][0],0
        shock=original.get(day,{}).get("broad3")
        if shock:
            g["shock"]=shock
        earliest=w.combine(g.get("reclaim"),shock)
        if earliest:
            g["either"]=earliest
        events[day]=g
    return {d:events[d] for d in DAYS}


def read():
    info=a.ready94.load(ROOT/"signals.json")
    m.check(info["code"]==version() and info["sha"]==m.digest(ROOT/"signals.csv"),"Changed schedule")
    with (ROOT/"signals.csv").open(newline="") as stream:
        return calendar({r["day"]:r for r in w.csv.DictReader(stream)})


def run():
    code=version()
    data=a.ready94.load(h.archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    rows={}
    for month in sorted(set(d[:7] for d in DAYS)):
        days=[d for d in h.DAYS if d[:7]==month]
        panel=h.load_month(month,days,data,verified)
        for day,x in zip(days,panel,strict=True):
            if day not in OLD:
                continue
            entry=impulse(x)
            if not entry:
                continue
            t,k=entry
            pull,reclaim=follow(x,t,k)
            m.check(impulse(x[:t])==entry and impulse(x[:t-1]) is None,"Future impulse")
            if pull:
                m.check(follow(x[:pull],t,k)==(pull,None),"Future pullback")
            if reclaim:
                m.check(follow(x[:reclaim],t,k)==(pull,reclaim) and follow(x[:reclaim-1],t,k)==(pull,None),
                        "Future crossing")
            change=x[t-1,:,3]/x[t-16,:,3]-1
            rows[day]=dict(day=day,asset=m.ASSETS[k],immediate=t,pullback=pull or -1,reclaim=reclaim or -1,
                  change=change[k],excess=change[k]-np.median(change),turnover=x[t-15:t,k,5].sum())
    events=calendar(rows)
    ROOT.mkdir(exist_ok=True,parents=True)
    path=ROOT/"signals.csv"
    m.save_csv(path,"day asset immediate pullback reclaim change excess turnover",[tuple(r.values()) for r in rows.values()])
    counts={k:sum(k in g for g in events.values()) for k in ARMS}
    overlap=sum("reclaim" in g and "shock" in g for g in events.values())
    m.check(len(DAYS)==993 and counts["shock"]==55 and version()==code,"Calendar mismatch")
    m.atomic(ROOT/"signals.json",json.dumps(dict(code=code,sha=m.digest(path),counts=counts,overlap=overlap),indent=2))
    print(counts,overlap,len(jobs(events)),"missing",sum(not src.path(*k).exists() for k in jobs(events)))


if __name__=="__main__":
    m.lower_priority()
    run()
