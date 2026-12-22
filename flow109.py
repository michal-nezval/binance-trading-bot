"""Learn the net advantage of an earlier entry from directional USDC prints."""
from concurrent.futures import ProcessPoolExecutor
import csv
import json
import numpy as np
import fit107 as f
import execution108 as x
import check108 as audit
from execution108 import m,a,r,s,SEC,MIN,WINDOWS,o

ROOT=m.BASE/"reports/flow109/rechecked"
ORIGINAL_TRAIN="ba2c775b4d881fbe81effe5a2ea5970e52172e0c40011e10c22057f670601fba"
FEATURES=f.NAMES+" move continuation balance recovery turn activity no_before no_first no_second"


def amount(side,begin,end):
    i,j=np.searchsorted(side.times,(begin,end))
    return np.array([side.amount[j]-side.amount[i],side.other[j]-side.other[i]],dtype=float)/o.f.UNITS


def flows(book,minute):
    edge=minute*MIN
    bins=[]
    for lo,hi in ((-30,0),(0,5),(5,10)):
        start,end=edge+lo*SEC,edge+hi*SEC
        q_buy,b_buy=amount(book.buy,start,end)
        b_sell,q_sell=amount(book.sell,start,end)
        bins.append((q_buy,q_sell,b_buy+b_sell))
    return np.array(bins)


def pressure(bins,close):
    m.check(bins.shape==(3,3) and np.isfinite(bins).all() and (bins>=0).all() and
            np.isfinite(close) and close>0,"Invalid tape bins")
    buy,sell,base=bins.T
    total=buy+sell
    seen=total>0
    m.check(np.array_equal(seen,base>0),"One-sided units")
    prices=np.divide(total,base,out=np.zeros(3),where=seen)
    imbalance=np.divide(buy-sell,total,out=np.zeros(3),where=seen)
    now=total[1:].sum()
    both=seen[1] and seen[2]
    move=now/base[1:].sum()/close-1 if now else 0.
    continuation=prices[2]/prices[1]-1 if both else 0.
    balance=(buy[1:].sum()-sell[1:].sum())/now if now else 0.
    recovery=balance-imbalance[0] if now and seen[0] else 0.
    turn=imbalance[2]-imbalance[1] if both else 0.
    activity=np.log((1+now/10)/(1+total[0]/30))
    return np.array([move,continuation,balance,recovery,turn,activity,*~seen],dtype=float)


def observation(ev,raw,book):
    t=ev["immediate"]
    np.testing.assert_array_equal(raw[:t,3],book.close[:t])
    earlier=f.features(raw[:t],ev["breadth"])
    audit.match(earlier[0],ev["drop"])
    bins=flows(book,t)
    return np.r_[earlier,pressure(bins,raw[t-1,3])]


def labels(book,t):
    result=[]
    for name in ("early","normal"):
        trade=x.order(book,t,o.f.TICKET,WINDOWS[name])
        other=audit.transaction(book,t,o.f.TICKET,WINDOWS[name])
        m.check(bool(trade)==bool(other) and (not trade or not trade.left),"Unverified label")
        y=trade.net if trade else 0.
        audit.match(y,other[0]["net"] if other else 0.)
        result.append(y)
    return result


def train_row(job):
    row,ev,h=job
    day,k=row["day"],row["asset"]
    t=ev["immediate"]
    raw=f.raw_day(day,k,h)
    book=f.original(row,ev,raw)
    features=observation(ev,raw,book)
    early,normal=labels(book,t)
    return (day,t,k,features,early-normal),early,normal


def subset(rows,n):
    return [(d,t,k,v[:n],y) for d,t,k,v,y in rows]


def fit(rows):
    return {"bars":f.fit(subset(rows,6)),"flow":f.fit(rows)}


def predict(rows,models):
    values={}
    for name,model in models.items():
        inputs=subset(rows,6) if name=="bars" else rows
        net,prob=f.predict(inputs,model)
        values[name]=[(float(v),float(u),bool(v>0 and (name=="bars" or not all(row[3][-2:]))))
                      for v,u,row in zip(net,prob,rows,strict=True)]
    return values


def inputs():
    return {path:m.digest(m.BASE/path) for path in ("plan109.json","flow109.py","reports/events107/train.csv",
            "reports/events107/model.json","reports/events107/result.json","reports/timing108/result.json",
            "execution108.py","check108.py",*f.version())}


def train():
    ROOT.mkdir(exist_ok=True,parents=True)
    code=inputs()
    meta=a.ready94.load(f.ROOT/"model.json")
    m.check(meta["inputs"]==f.version() and meta["train"]==m.digest(f.ROOT/"train.csv"),"Changed training panel")
    if (ROOT/"models.json").exists():
        old=a.ready94.load(ROOT/"models.json")
        m.check(old["inputs"]==code and old["train"]==m.digest(ROOT/"train.csv"),"Frozen fit mismatch")
        return
    grid=f.schedule()
    hashes=a.ready94.load(s.ROOT/"signals.json")["archives"]
    jobs=[(row,grid[row["day"]],f.candle_hash(hashes,row["day"],row["asset"])) for row in f.inventory()]
    with (f.ROOT/"train.csv").open(newline="") as src:
        original=list(csv.DictReader(src))
    train=[]
    samples=[]
    with ProcessPoolExecutor(max_workers=3,initializer=m.lower_priority) as pool:
        for record,reference in zip(pool.map(train_row,jobs),original,strict=True):
            row,early,normal=record
            day,t,k,v,y=row
            m.check((day,t,k)==(reference["day"],int(reference["minute"]),reference["asset"]),"Wrong training sample")
            audit.match(normal,reference["net"])
            train.append(row)
            samples.append((day,t,k,*v,early,normal,y))
            if len(train)%50==0:
                print("Verified",len(train),flush=True)
    m.check(len(train)==284 and inputs()==code,"Incomplete training")
    models=fit(train)
    m.save_csv(ROOT/"train.csv","day minute asset "+FEATURES+" early normal difference",samples)
    m.check(m.digest(ROOT/"train.csv")==ORIGINAL_TRAIN,"Training sample changed after audit correction")
    result=dict(inputs=code,models=models,columns=FEATURES.split(),train=m.digest(ROOT/"train.csv"))
    m.atomic(ROOT/"models.json",json.dumps(result,indent=2,allow_nan=False))
    print("Fitted",len(train),models["flow"]["base_net"],models["flow"]["base_probability"])


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"flow109.lock") as locked:
        if locked:
            train()
