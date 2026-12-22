"""Post-hoc timing stability, never choose the highest-return second."""
import json
import numpy as np
import audit127 as audit
from score127 import z,check,m,r,ROOT,WINDOWS,bootstrap

LAGS=tuple(range(30,91))


def summarize(days,cache):
    series=[]
    rows=[]
    for sec in LAGS:
        stats,net,_=r.account(days,cache[sec])
        skip=sorted(net,key=net.get,reverse=True)[:3]
        alt,_,_=r.account(days,cache[sec],skip)
        rows.append((sec,stats["net"],alt["net"],stats["filled"],stats["stopped"],stats["halt"]))
        series.append(list(net.values()))
    x=np.array(series)
    avg=x.mean(0)
    ex=np.array([row[2] for row in rows])
    total=x.sum(1)
    def band(radius):
        take=abs(np.array(LAGS)-60)<=radius
        return dict(n=int(take.sum()),mean=float(total[take].mean()),median=float(np.median(total[take])),
            positive=int((total[take]>0).sum()),positive_ex3=int((ex[take]>0).sum()),
            low=float(total[take].min()),high=float(total[take].max()))
    return dict(bands={str(i):band(i) for i in (5,15,30)},mean_ex3=float(ex.mean()),
                balanced_bounds=bootstrap(avg,np.zeros(len(avg)))["vs_cash"],
                halts=sum(bool(row[5]) for row in rows)),rows


def run():
    report=r.ready94.load(ROOT/"result.json")
    info=r.ready94.load(ROOT/"audit.json")
    m.check(info["code"]==m.digest(m.BASE/"audit127.py") and info["source"]==m.digest(ROOT/"result.json")
            and report["code"]==audit.s.version(),"Unverified experiment")
    cache={t:{} for t in LAGS}
    checked=0
    for day,asset,book,at,tick in z.selected():
        for sec in LAGS:
            rule=z.Timing("grid",sec,60)
            out=z.execute(book,at,tick,rule)
            audit.verify(book,at,tick,rule,out)
            cache[sec].setdefault(day,[]).append((asset,at,out[0] if out else None))
            checked+=1
    summary={}
    rows=[]
    for label,days in WINDOWS.items():
        summary[label],timing=summarize(days,cache)
        original=report["periods"][label]["arms"]["grid_60_60"]
        check.match(timing[LAGS.index(60)][1],original["all"]["net"])
        check.match(timing[LAGS.index(60)][2],original["ex3"]["net"])
        rows.extend((label,*row) for row in timing)
    path=ROOT/"jitter.csv"
    m.save_csv(path,"window latency net ex3 fills stops halt",rows)
    result=dict(checked=checked,periods=summary,sha=m.digest(path),source=m.digest(ROOT/"audit.json"),
                code=m.digest(m.BASE/"jitter127.py"))
    m.atomic(ROOT/"jitter.json",json.dumps(result,indent=2,allow_nan=False))
    print(summary["all"])


if __name__=="__main__":
    m.lower_priority()
    run()
