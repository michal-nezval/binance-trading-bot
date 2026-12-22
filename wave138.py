"""One relative upside impulse and its following anchored VWAP retest per day."""
import csv
import json
import numpy as np
import history119 as h
import breadth132 as b
from score132 import schedule
from breadth132 import m,a
import execution135 as e

ROOT=m.BASE/"reports/wave138"
DAYS=tuple(a.DAYS)
CUT=DAYS.index("2026-04-01")
WINDOWS=dict(early=DAYS[:CUT],recent=DAYS[CUT:],combined=DAYS)
ARMS=("reclaim","pullback","immediate","btc","shock","either")


def version():
    return dict(b.version(),**{k:m.digest(m.BASE/k) for k in ("plan138.json","wave138.py","score132.py",
        "reports/breadth132/signals.json","reports/size135/result.json","reports/size135/audit.json",
        "reports/tape100/manifest.json","reports/tape95/manifest.json")})


def impulse(raw):
    n=min(len(raw)//5,255)
    if n<4:
        return None
    bars=raw[:n*5].reshape(n,5,8,8)
    close=bars[:,-1,:,3]
    base=bars[:,:,:,4].sum(1)
    quote=bars[:,:,:,5].sum(1)
    live=((quote[:-3]>0)&(quote[3:]>0)).all(1)
    ratio=close[3:]/close[:-3]
    excess=ratio-np.median(ratio,axis=1,keepdims=True)
    total=quote[1:-2]+quote[2:-1]+quote[3:]
    qty=base[1:-2]+base[2:-1]+base[3:]
    ok=(live[:,None]&(ratio>=1.03)&(excess>=.02)&(total>=50000)&(close[3:]*qty>total))
    times=np.flatnonzero(ok.any(1))
    if not len(times):
        return None
    j=times[0]
    k=int(np.argmax(np.where(ok[j],excess[j],-np.inf)))
    return int(5*(j+4)),k


def follow(raw,at,k):
    m.check(at%5==0 and 20<=at<=1275 and len(raw)>=at,"Bad impulse clock")
    pre=raw[at-16,k,3]
    pull=None
    for t in range(at+5,min(len(raw),at+60)+1,5):
        close=raw[t-1,k,3]
        if close<=pre:
            return pull,None
        if raw[t-5:t,k,5].sum()<=0:
            continue
        base,quote=raw[at-15:t,k,4:6].sum(0)
        if close*base<=quote:
            if pull is None:
                pull=t
        elif pull is not None:
            return pull,t
    return pull,None


def combine(reclaim,shock):
    if shock and (not reclaim or shock[0]<=reclaim[0]):
        return shock
    return reclaim


def calendar(rows):
    events={}
    original=schedule()
    for day in DAYS:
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
        earliest=combine(g.get("reclaim"),shock)
        if earliest:
            g["either"]=earliest
        events[day]=g
    return events


def read():
    info=a.ready94.load(ROOT/"signals.json")
    path=ROOT/"signals.csv"
    m.check(info["code"]==version() and info["sha"]==m.digest(path),"Wrong signals")
    with path.open(newline="") as src:
        rows={r["day"]:r for r in csv.DictReader(src)}
    m.check(len(rows)==info["counts"]["immediate"],"Incomplete calendar")
    return calendar(rows)


def run():
    code=version()
    data=a.ready94.load(h.archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    rows={}
    for month in sorted(set(d[:7] for d in DAYS)):
        days=[d for d in h.DAYS if d[:7]==month]
        panel=h.load_month(month,days,data,verified)
        for day,x in zip(days,panel,strict=True):
            if day not in DAYS:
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
    m.check(len(DAYS)==539 and counts["shock"]==20 and version()==code,"Calendar mismatch")
    m.atomic(ROOT/"signals.json",json.dumps(dict(code=code,sha=m.digest(path),counts=counts,overlap=overlap),indent=2))
    print(counts,overlap)


if __name__=="__main__":
    m.lower_priority()
    run()
