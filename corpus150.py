"""Paired exact and approximate timing outcomes on identical USDC proposals."""
from bisect import bisect_left
import json
import numpy as np
import score149 as s
from score149 import tr,prior,m,f,e,b,CAP
from fast148 import MIN,SEC

ROOT=m.BASE/"reports/prints150"
DAYS=b.WINDOWS["prints"]
EXTRA=[k+str(sec) for sec in (5,10) for k in ("price","pressure","volume","seen")]
NAMES=tr.NAMES+EXTRA
LOAD=prior.LOAD


def version():
    return dict(s.version(),**{k:m.digest(m.BASE/k) for k in ("plan150.json","corpus150.py",
        "reports/timing149/result.json","reports/timing149/audit.json","reports/tape100/manifest.json",
        "reports/tape95/manifest.json","reports/market92/verified.json","reports/breadth132/tapes.json")})


def amount(side,lo,hi):
    i,j=bisect_left(side.times,lo),bisect_left(side.times,hi)
    return (int(side.amount[j])-int(side.amount[i]))/1e8,(int(side.other[j])-int(side.other[i]))/1e8


def flow(market,t,px,drop,volume):
    m.check(20<=t<=1335 and t%5==0 and min(px,drop,volume)>0,"Invalid decision")
    out=[]
    for sec in (0,5):
        start=t*MIN+sec*SEC
        buy,units=amount(market.buy,start,start+5*SEC)
        qty,sell=amount(market.sell,start,start+5*SEC)
        q=buy+sell
        price=(q/(units+qty)/px-1)/drop if q else 0.
        out.extend((price,(buy-sell)/(1+q),np.log1p(q*60/volume),float(q>0)))
    m.check(np.isfinite(out).all(),"Invalid flow")
    return out


def measure(day,x,t,k,market,proxy):
    key=(day,t,m.ASSETS[k])
    drop,z=tr.features(x[:t],k)
    micro=flow(market,t,x[t-1,k,3],drop,x[t-5:t,k,5].sum())
    estimated=[tr.outcome(proxy,t,i) for i in (0,1)]
    txs=[f.checked(market,key,CAP,e.RULES["normal"],"ten",{},None,f.CLOCKS[arm]) for arm in ("early","standard")]
    m.check(all(tx is None or tx.left==0 for tx in txs),"Incomplete sale "+day)
    return (*key,drop,*z,*micro,*estimated,*(tx.net if tx else 0. for tx in txs),
            *(tx.paid if tx else 0. for tx in txs))


def read_tape(day,asset,old,files):
    if day in b.OLD:
        src=e.prior.r.f
        path=src.path(day,asset)
        return src.tape.read(path,day,asset,old[path.name])
    return e.r.tape.read(day,asset,files)


def corpus():
    schedule,_,_,old,files=e.prior.r.inputs()
    archive=LOAD(b.h.archive.ROOT/"signals.json")["archives"]
    verified=tr.a.panel.verified()
    for month in sorted(set(d[:7] for d in b.DAYS)):
        days=[d for d in b.DAYS if d[:7]==month]
        panel=b.h.load_month(month,days,archive,verified)
        count=0
        for day,x in zip(days,panel,strict=True):
            frozen={v for key,v in schedule.get(day,{}).items() if key in tr.LEVELS}
            picks=sorted(frozen) if day in b.OLD else list(tr.model.events(x,.005))
            m.check(frozen<=set(picks) and len(set(picks))==len(picks),"Lost signal "+day)
            rows=[]
            for k in sorted({k for t,k in picks}):
                market=read_tape(day,m.ASSETS[k],old,files)
                np.testing.assert_array_equal(x[:,k,3],market.close)
                proxy=tr.p.proxy.minutes(x[:,k])
                for t,i in picks:
                    if i==k:
                        rows.append(measure(day,x,t,k,market,proxy))
                del market
            count+=len(rows)
            yield from sorted(rows)
        print(month,count,flush=True)


def run():
    code=version()
    m.check(LOAD(s.ROOT/"audit.json")["source"]==m.digest(s.ROOT/"result.json") and
            LOAD(s.ROOT/"result.json")["code"]==s.version(),"Changed study")
    ROOT.mkdir(exist_ok=True,parents=True)
    rows=list(corpus())
    m.check(code==version() and len(set(r[:2] for r in rows))==len(rows),"Source drift or duplicate")
    file=ROOT/"corpus.csv"
    m.save_csv(file,"day minute asset drop "+" ".join(NAMES)+" proxy_early proxy_wait early wait paid_early paid_wait",rows)
    seed=sum(r[0] in b.OLD for r in rows)
    info=dict(code=code,sha=m.digest(file),seed=seed,recent=len(rows)-seed,days=len({r[0] for r in rows}))
    m.atomic(ROOT/"input.json",json.dumps(info,indent=2))
    print(seed,len(rows)-seed,info["days"])


if __name__=="__main__":
    m.lower_priority()
    run()
