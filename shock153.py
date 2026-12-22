"""Causal first common drawdown triggers, using verified minute archives only."""
import json
import numpy as np
import breadth132 as b
import score152 as z
from score152 import m,e,ROOT as BASE,TEST,CLOCK,s,u,LOAD

ROOT=m.BASE/"reports/shock153"
LEVELS=(175,200,225,300)
ARMS=dict(gated=200,original=0,mechanical=200,once=200,bitcoin=200,worst=200,
          lower=175,higher=225,deep=300)
COSTS=(*s.COSTS,"combined_stress")


def version():
    return dict(z.version(),**{k:m.digest(m.BASE/k) for k in ("shock153.py","plan153.json",
         "reports/guard152/result.json","reports/guard152/audit.json","reports/guard152/context.json",
         "reports/breadth132/signals.json","breadth132.py","reports/market92/verified.json")})


def evidence():
    ref=LOAD(BASE/"result.json")
    m.check(ref["code"]==z.version() and LOAD(BASE/"audit.json")["source"]==m.digest(BASE/"result.json")
            ==LOAD(BASE/"context.json")["source"] and
            all(m.digest(BASE/k)==v for k,v in ref["files"].items()),"Changed evidence")
    return ref


def triggers(close,active):
    m.check(close.shape==active.shape and close.ndim==2 and close.shape[1]==8
            and 4<=len(close)<=267 and (close>0).all() and np.isfinite(close).all(),"Bad bars")
    prior=close[:-3]
    latest=close[3:]
    usable=active[3:]&active[:-3]
    out={}
    for level in LEVELS:
        eligible=(latest<=prior*(1-level/10000))&usable
        js=np.flatnonzero(eligible.sum(1)>=4)
        if len(js):
            j=js[0]
            key=int(np.argmin(np.where(eligible[j],latest[j]/prior[j],np.inf)))
            out[level]=(int(CLOCK[j]),key)
    return out


def schedule():
    verified=u.d.a.panel.verified()
    result={}
    old={(r["day"],int(r["arm"][-1])*100):(int(r["minute"]),m.ASSETS.index(r["asset"]))
         for r in b.read() if r["arm"] in ("broad2","broad3")}
    for month in sorted(set(day[:7] for day in TEST)):
        days=[day for day in m.DAYS if day[:7]==month]
        close=np.empty((len(days),267,8))
        active=np.empty_like(close,dtype=bool)
        for k,asset in enumerate(m.ASSETS):
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==verified[path.name],"Changed minute panel")
            with np.load(path,allow_pickle=False) as data:
                m.check(data["days"].tolist()==days and tuple(data["columns"])==m.COLUMNS
                        and data["asset"].item()==asset,"Misaligned day")
                values=data["values"][:,:1335]
                close[:,:,k]=values[:,4::5,3]
                active[:,:,k]=values[:,:,5].reshape(len(days),267,5).sum(-1)>0
        for day,x,v in zip(days,close,active,strict=True):
            if day not in TEST:
                continue
            events=result[day]=triggers(x,v)
            for level in (200,300):
                m.check(events.get(level)==old.get((day,level)),"Different 132 trigger")
            for level,(t,k) in events.items():
                m.check(triggers(x[:t//5],v[:t//5])[level]==(t,k),"Noncausal gate")
    m.check(tuple(result)==TEST,"Missing days")
    return result


def signals(arm,source,events):
    level=ARMS[arm]
    if not level:
        return source
    out=np.zeros_like(source)
    if level not in events:
        return out
    minute,worst=events[level]
    start=(minute-20)//5
    if arm=="mechanical":
        out[start,worst]=1.
        return out
    out[start:]=source[start:]
    rows=np.flatnonzero(out.max(1)>0)
    if arm=="once" and len(rows):
        out[rows[0]+1:]=0.
    if arm in ("bitcoin","worst"):
        out[:]=0.
        out[rows,0 if arm=="bitcoin" else worst]=source[rows].max(axis=1)
    return out


def run():
    code=version()
    evidence()
    events=schedule()
    ROOT.mkdir(exist_ok=True,parents=True)
    file=ROOT/"triggers.csv"
    m.save_csv(file,"day bps minute asset",[(day,l,t,m.ASSETS[k]) for day,items in events.items()
                                            for l,(t,k) in items.items()])
    counts={l:sum(l in items for items in events.values()) for l in LEVELS}
    m.check(version()==code,"Input changed")
    m.atomic(ROOT/"input.json",json.dumps(dict(code=code,sha=m.digest(file),counts=counts),indent=2))
    print(counts)


if __name__=="__main__":
    m.lower_priority()
    run()
