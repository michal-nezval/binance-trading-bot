"""Cross-quote spot regime at a known shock clock. Never expose later bars to feature code."""
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import json
import numpy as np
import paths134 as p
import tapes156 as t
import execution135 as e
import scale135 as ref
from paths134 import m,a,b
from tapes156 import LOAD

ROOT=m.BASE/"reports/regime157"
HISTORY=7*1440+16
FIELDS="selected fourth surprise trend1h trend1d trend7d relative day_speed week_speed floor bounce last1m buyers turnover".split()
MODELS=("depth","regime")
END="2024-03-30"


def version():
    return dict(ref.version(),**{k:m.digest(m.BASE/k) for k in ("regime157.py","plan157.json","recovery131.py",
        "reports/early156/signals.json","tapes156.py","source156.py","reports/size135/result.json",
        "reports/size135/audit.json","reports/breadth132/signals.csv")})


def features(prefix,k):
    m.check(prefix.shape==(HISTORY,8,8) and np.isfinite(prefix).all(),"Missing history")
    price=prefix[:,:,3]
    m.check((price>0).all(),"Bad price")
    now,base=price[-1],price[-16]
    loss=1-now/base
    fourth=np.sort(loss)[-4]
    # Returns from non-overlapping 15min intervals ending immediately before the fall.
    before=np.log(price[:-15:15])
    common=np.median(np.diff(before,axis=0),axis=1)
    def volatility(n):
        return max(.0001,np.sqrt(np.mean(common[-n:]**2)))
    hour,day,week=map(volatility,(4,96,672))
    trend=[np.median(before[-1]-before[-1-n]) for n in (4,96,672)]
    relative=before[-1,k]-before[-97,k]-trend[1]
    distance=np.median(np.log(base/price[-1455:-15].min(0)))
    vol=prefix[-5:,:,5].sum(0)
    prior=prefix[-75:-15,:,5].sum(0)
    pressure=np.median((2*prefix[-5:,:,7].sum(0)-vol)/(1+vol))
    turnover=np.median(np.log((1+vol/5)/(1+prior/60)))
    out=np.r_[loss[k],fourth,np.arcsinh(fourth/day),trend,relative,np.log(hour/day),np.log(day/week),
              distance,np.median(now/prefix[-5:,:,2].min(0)-1),np.median(now/price[-2]-1),pressure,turnover]
    m.check(len(out)==len(FIELDS) and np.isfinite(out).all(),"Bad feature")
    return out


def panel(month,files,workers):
    def one(asset):
        name=asset+"USDT-1m-"+month+".zip"
        if month<"2022":
            meta,raw=t.g.bars(asset+"USDT",month)
            m.check(files[name]==meta["sha"],"2021 mismatch")
            return raw
        path=p.h.spot.ROOT/name
        sha=m.digest(path)
        raw=p.h.spot.read(asset,month)
        m.check(files.get(name,sha)==sha and m.digest(path)==sha,"Source changed")
        files[name]=sha
        return raw.reshape(-1,1440,8)
    return np.stack(list(workers.map(one,m.ASSETS)),axis=2)


def target(x,at,k,den):
    book=p.proxy.minutes(x[:,k])
    returns=[]
    for sc in ("normal","late"):
        tx=e.z.price(book,at,500,e.RULES[sc])
        if not tx or tx.left:
            return None
        returns.append(tx.net/tx.paid)
    y=np.array(returns)
    m.check(den>=.01-1e-12 and np.isfinite(y).all(),"Invalid training shock")
    return (*returns,np.mean(y>0),np.mean(np.clip(y/den,-1,1)))


def extract():
    info=t.read()
    files={r["name"]:r["sha"] for r in info["sources"] if "USDT" in r["name"]}
    known=LOAD(b.h.archive.ROOT/"signals.json")["archives"]
    files.update({k:v for k,v in known.items() if "USDT-1m-" in k and k.endswith(".zip")})
    test={r["day"]:(int(r["minute"]),m.ASSETS.index(r["asset"])) for r in b.read() if r["arm"]=="broad3"}
    m.check(len(test)==55 and min(test)>"2024-03-31" and max(test)<"2026-12","Uncovered clock")
    training=[]
    signals=[]
    history=deque(maxlen=8)
    excluded={d for _,d in t.GAPS}
    skipped=[]
    with ThreadPoolExecutor(4) as workers:
        for month in t.g.spot.months("2021-01","2026-12"):
            for i,x in enumerate(panel(month,files,workers),1):
                day=f"{month}-{i:02d}"
                if day in excluded or m.stamp(day) in p.h.spot.EXCLUDED:
                    history.clear()
                    continue
                m.check(np.isfinite(x).all(),"Unexpected gap "+day)
                picks=p.proposals(x) if day<=END else ([test[day]] if day in test else [])
                if picks:
                    stream=np.concatenate([*history,x])
                    rows=[]
                    for at,k in picks:
                        end=len(stream)-1440+at
                        if end<HISTORY:
                            skipped.append((day,at))
                            continue
                        f=features(stream[end-HISTORY:end],k)
                        if day<=END:
                            y=target(x,at,k,f[0])
                            if y is not None:
                                rows.append((day,at,m.ASSETS[k],*f,*y))
                        else:
                            signals.append((day,at,m.ASSETS[k],*f))
                    training.extend((*r,1/len(rows)) for r in rows)
                history.append(x.copy())
            if month.endswith(("01","07")):
                print(month,len(training),len(signals),flush=True)
    m.check([r[0] for r in signals]==sorted(test),"Missing prediction")
    return training,signals,files,skipped


def run():
    code=version()
    train,test,files,skipped=extract()
    ROOT.mkdir(exist_ok=True,parents=True)
    header="day minute asset "+" ".join(FIELDS)
    m.save_csv(ROOT/"training.csv",header+" normal late win value weight",train)
    m.save_csv(ROOT/"signals.csv",header,test)
    data={name:m.digest(ROOT/name) for name in ("training.csv","signals.csv")}
    m.check(version()==code,"Source drift")
    m.atomic(ROOT/"input.json",json.dumps(dict(code=code,files=files,data=data,skipped=skipped),indent=2))
    print(len(train),len(test),len(files),len(skipped))


if __name__=="__main__":
    m.lower_priority()
    run()
