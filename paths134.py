"""Path data for dynamic liquidation, no training labels on USDC."""
import json
import numpy as np
import hazard133 as h
import score133 as z
import rebound103 as proxy
from score133 import s,a,m,b,ref
from score129 import o

ROOT=m.BASE/"reports/paths134"
AGES=tuple(range(5,60,5))
NAMES="drop coin1 coin5 coin15 market1 market5 market15 fourth15 low pressure market_pressure turnover".split()
ENTRIES=("risk","broad2","broad3")
TEST=h.DAYS


def version():
    return dict(z.version(),**{k:m.digest(m.BASE/k) for k in ("paths134.py","plan134.json","rebound103.py",
           "reports/hazard133/result.json","reports/hazard133/audit.json","reports/hazard133/reaction.json")})


def features(prefix,t,k):
    m.check(len(prefix)-t in AGES and t>=20,"Wrong clock")
    p=prefix[-1,:,3]
    drop=1-prefix[t-1,k,3]/prefix[t-16,k,3]
    m.check(drop>=.01-1e-12,"Not a shock")
    moves=np.stack([(p/prefix[-1-d,:,3]-1)/drop for d in (1,5,15)])
    vol=prefix[-5:,:,5].sum(0)
    buy=prefix[-5:,:,7].sum(0)
    prior=prefix[-15:-5,k,5].sum()
    pressure=(2*buy-vol)/(1+vol)
    low=prefix[-5:,k,2].min()
    out=np.r_[drop,moves[:,k],np.median(moves,axis=1),np.sort(moves[-1])[3],
              (p[k]/low-1)/drop,pressure[k],np.median(pressure),np.log((1+vol[k]/5)/(1+prior/10))]
    m.check(np.isfinite(out).all() and len(out)==len(NAMES),"Bad features")
    return out


def proposals(x):
    price=x[4:1335:5,:,3]
    active=x[:1335,:,5].reshape(-1,5,8).sum(1)>0
    selections=set()
    for threshold in (.99,.98,.97):
        ok=(price[3:]<=price[:-3]*threshold)&active[3:]&active[:-3]
        rows=np.flatnonzero(ok.sum(1)>=4)
        if len(rows):
            j=rows[0]
            k=int(np.argmin(np.where(ok[j],price[j+3]/price[j],np.inf)))
            selections.add((int(5*(j+4)),k))
    return sorted(selections)


def example(x,t,k):
    book=proxy.minutes(x[:,k])
    states={}
    def track(slot,state):
        age=slot*5-t
        if age in AGES:
            states[age]=state[0,3]
        return s.hold(slot,state)
    tx=s.q.order(book,t//5,o.f.TICKET,"normal",track,False)
    if not tx or not states:
        return None
    delay,share,_,sell=o.f.rates("normal")
    m.check(tx.trigger<=t+60 and tx.left==0,"Invalid expiry")
    samples=[]
    for age in AGES:
        if age not in states:
            m.check(t+age>=tx.trigger,"Missed step")
            break
        f=features(x[:t+age],t,k)
        exit_fill=book.sell.take(t+age+delay,1440,tx.qty,share)
        net=float(exit_fill.got)*sell-tx.paid
        samples.append((age,*f,float(states[age])/f[0],tx.paid,net,tx.net))
    return samples


def iter_train(files):
    for month in sorted(set(d[:7] for d in h.TRAIN)):
        series=[]
        for asset in m.ASSETS:
            f=h.spot.ROOT/f"{asset}USDT-1m-{month}.zip"
            m.check(m.digest(f)==files[f.name],"USDT source changed")
            series.append(h.spot.read(asset,month))
        panel=np.stack(series,axis=1).reshape(-1,1440,8,8)
        for day,x in zip([d for d in h.TRAIN if d[:7]==month],panel):
            if m.stamp(day) in h.spot.EXCLUDED:
                m.check(np.isnan(x).all(),"Not quarantined")
                continue
            picks=proposals(x)
            for t,k in picks:
                samples=example(x,t,k)
                if samples:
                    for sample in samples:
                        yield day,t,m.ASSETS[k],1/len(picks),*sample
        if month.endswith(("01","07")):
            print("train",month,flush=True)


def schedule():
    signals,_,_=z.schedule()
    return {day:{key:arms[z.SLOTS[key]] for key in ENTRIES if z.SLOTS[key] in arms}
            for day,arms in signals.items()}


def iter_test(files):
    events=schedule()
    verified=a.panel.verified()
    for month in sorted(set(d[:7] for d in TEST)):
        days=[d for d in TEST if d[:7]==month]
        panel=b.h.load_month(month,days,files,verified)
        for day,x in zip(days,panel,strict=True):
            for t,k in sorted(set(events.get(day,{}).values())):
                m.check((t,k) in proposals(x),"Not a first proposal")
                for age in AGES:
                    yield day,t,m.ASSETS[k],age,*features(x[:t+age],t,k)
        if month.endswith(("01","07")):
            print("test",month,flush=True)


def run():
    code=version()
    m.check(a.ready94.load(z.ROOT/"audit.json")["source"]==m.digest(z.ROOT/"result.json"),"Invalid risk test")
    files=a.ready94.load(b.h.archive.ROOT/"signals.json")["archives"]
    ROOT.mkdir(exist_ok=True,parents=True)
    tr=list(iter_train(files))
    te=list(iter_test(files))
    m.save_csv(ROOT/"training.csv","day minute asset weight age "+" ".join(NAMES)+" held paid now expiry",tr)
    m.save_csv(ROOT/"paths.csv","day minute asset age "+" ".join(NAMES),te)
    info=dict(code=code,train=len(tr),cases=sum(row[4]==5 for row in tr),days=len(set(row[0] for row in tr)),
              test=len(te),files={k:m.digest(ROOT/k) for k in ("training.csv","paths.csv")})
    m.check(code==version(),"Changed evidence")
    m.atomic(ROOT/"input.json",json.dumps(info,indent=2))
    print(len(tr),info["cases"],info["days"],len(te))


if __name__=="__main__":
    m.lower_priority()
    run()
