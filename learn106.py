"""One frozen pre-April-2024 model. No USDC returns in fit or input transforms."""
import csv
import io
import json
from hashlib import sha256
import numpy as np
import replay104 as p
from replay104 import r,m,o,s,a

ROOT=m.BASE/"reports/learn106"
CUT="2024-03-31"
FIRST="2024-04-01"
NAMES="change breadth acceleration bounce buyer turnover"


def features(prefix,breadth):
    m.check(prefix.ndim==2 and prefix.shape[1]==8 and len(prefix)>=20 and
            np.isfinite(prefix[-20:]).all() and 4<=breadth<=8,"Bad event prefix")
    close=prefix[:,3]
    change=close[-1]/close[-16]-1
    recent=prefix[-5:,5].sum()
    prior=prefix[-15:-5,5].sum()
    low=np.min(prefix[-15:,2])
    m.check(low>0 and recent>0 and prior>=0 and change<=-.03+1e-12,"Not a valid shock")
    buyer=prefix[-5:,7].sum()/recent
    m.check(0<=buyer<=1+1e-12,"Invalid turnover")
    return np.array([change,breadth,close[-1]/close[-6]-1-change/3,
                     close[-1]/low-1,buyer,np.log((1+recent/5)/(1+prior/10))])


def value(market,at,asset):
    t=r.q.order(market,at//5,o.f.TICKET,"normal",lambda i,state:r.hour(m.ASSETS.index(asset),i,state),
                diagnostics=False)
    m.check(t is None or t.left==0,"Unfinished label")
    return t.net if t else 0.


def samples(events,quote):
    for day,item in events.items():
        if quote=="USDT" and day>=CUT:
            continue
        ev=item["signal"]
        if not ev:
            continue
        m.check(not item["excluded"] and (quote=="USDT" or day>=FIRST),"Ineligible day")
        asset,at=ev["asset"],ev["immediate"]
        raw=r.raw_event(quote,day,ev)
        x=features(raw[:at],ev["breadth"])
        m.check(abs(x[0]-ev["drop"])<1e-12,"Inconsistent price")
        y=value(r.minutes(raw),at,asset) if quote=="USDT" else None
        yield day,at,asset,x,y


def design(x,model):
    z=(np.asarray(x)-model["mean"])/model["sd"]
    return np.column_stack((np.ones(len(z)),np.clip(z,-3.,3.)))


def sigmoid(logit):
    return 1/(1+np.exp(-np.clip(logit,-40,40)))


def fit(rows):
    days=[row[0] for row in rows]
    m.check(days==sorted(set(days)) and max(days)<CUT and min(days)>="2022-01-01","Date leakage")
    x=np.stack([row[3] for row in rows])
    y=np.array([row[4] for row in rows],dtype=float)
    n,k=x.shape
    won=(y>0).astype(float)
    m.check(np.isfinite(x).all() and np.isfinite(y).all() and 0<won.mean()<1,"Bad labels")
    sd=x.std(0)
    model=dict(first=days[0],last=days[-1],n=n,mean=x.mean(0).tolist(),
               sd=np.where(sd>1e-12,sd,1.).tolist(),base_probability=float(won.mean()),
               base_net=float(y.mean()))
    z=design(x,model)
    penalty=np.diag(np.r_[0.,np.ones(k)*n/8])
    model["money"]=np.linalg.solve(z.T@z+4*penalty,z.T@y).tolist()
    b=np.zeros(k+1)
    for _ in range(50):
        prob=sigmoid(z@b)
        g=z.T@(prob-won)+penalty@b
        if np.max(np.abs(g))<1e-10:
            break
        h=z.T@((prob*(1-prob))[:,None]*z)+penalty
        b-=np.linalg.solve(h,g)
    else:
        raise ValueError("Logistic fit did not converge")
    model["win"]=b.tolist()
    return model


def predict(rows,model):
    z=design(np.stack([row[3] for row in rows]),model)
    net=z@model["money"]
    prob=sigmoid(z@model["win"])
    m.check(np.isfinite(net).all() and np.isfinite(prob).all(),"Bad forecast")
    return net,prob


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan106.json","learn106.py","evaluate106.py","audit99.py",
            "reports/shocks104/result.json","reports/shocks104/audit.json",*p.version(),*s.version())}


def locked_csv(name,header,rows):
    buf=io.StringIO()
    writer=csv.writer(buf)
    writer.writerow(header.split())
    writer.writerows(rows)
    text=buf.getvalue()
    path=ROOT/name
    if not path.exists():
        m.atomic(path,text)
    m.check(m.digest(path)==sha256(text.encode("utf8")).hexdigest(),"CSV differs from frozen copy")


def freeze(data):
    ROOT.mkdir(exist_ok=True,parents=True)
    inputs=version()
    train=list(samples(data["old_usdt"],"USDT"))
    test=list(samples({**data["old_usdc"],**data["prints"]},"USDC"))
    m.check(len(train)==52 and len(test)==55 and m.stamp(FIRST)-m.stamp(CUT)==s.DAY,"Split changed")
    model=fit(train)
    net,prob=predict(test,model)
    locked_csv("train.csv","day minute asset "+NAMES+" net",
               [(d,t,k,*x,y) for d,t,k,x,y in train])
    locked_csv("predictions.csv","day minute asset "+NAMES+" expected probability accept",
               [(d,t,k,*x,float(v),float(u),int(v>0)) for (d,t,k,x,_),v,u in zip(test,net,prob,strict=True)])
    doc=dict(inputs=inputs,model=model,columns=NAMES.split(),train=m.digest(ROOT/"train.csv"),
             forecasts=m.digest(ROOT/"predictions.csv"))
    target=ROOT/"model.json"
    if target.exists():
        m.check(json.loads(target.read_text())==doc,"Frozen forecast mismatch")
    else:
        m.atomic(target,json.dumps(doc,indent=2,allow_nan=False))
    return model,{row[0]:(float(v),float(u)) for row,v,u in zip(test,net,prob,strict=True)}


if __name__=="__main__":
    freeze(s.load())
