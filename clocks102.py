"""Reproduce the 81 single forecasts and stagger them on three 15-minute grids."""
import csv
import json
import numpy as np

import model95 as a
import observe86 as obs
import train95
import wide78 as w
from model95 import m,o


ROOT=m.BASE/"reports/clocks102"
DAYS=a.DAYS
PRIOR=w.OUT/"single"/"scores.npz"
LIMIT=(w.LAST-1)*3
ARMS=("five","quarter","offset5","offset10")


def sources():
    keys=("clocks102.py","plan102.json","observe86.py","freeze86.py","wide78.py",
          "train95.py","model95.py","candles92.py","periodic27_data.py","plan80.json",
          "reports/filter85/signals.csv","reports/filter85/trades.csv","reports/filter85/simulation.csv")
    return {str(f):m.digest(m.BASE/f) for f in (*keys,w.BASE/"models.csv",w.OUT/"models.csv",PRIOR)}


def rows(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def quarter(day):
    return f"{day[:4]}-{1+(int(day[5:7])-1)//3*3:02d}"


def models(period):
    import lightgbm as lgb
    teacher,=[r for r in rows(w.BASE/"models.csv") if r["first_month"]==period]
    direct,=[r for r in rows(w.OUT/"models.csv") if r["quarter"]==period and r["label"]=="single"]
    older,latest=teacher["last_training_day"],direct["last_fit"]
    m.check(older==latest and m.stamp(older)+2*a.DAY==m.stamp(period+"-01"),"Incorrect model cutoff")
    means=np.array([float(teacher["mean_"+name]) for name in ("loss","other","win")])
    files=w.BASE/f"model-{period}.txt",w.OUT/f"single-{period}.txt"
    hashes={str(p):m.digest(p) for p in files}
    m.check(list(hashes.values())==[teacher["sha"],direct["sha"]],"Weights changed")
    return (*[lgb.Booster(model_file=str(p)) for p in files],means),dict(last=older,weights=hashes)


def inputs(panel,offset):
    """Return one stream, including the final full feature row of that clock."""
    m.check(panel.shape==(len(m.ASSETS),2880,8) and offset in (0,1,2),"Bad bar context")
    start=offset*5
    n=(LIMIT-offset)//3+1
    bars,_=obs.aggregate(panel[:,start:start+1440+15*(n-1)])
    x=obs.features(bars)
    m.check(x.shape==(1,n,len(m.ASSETS),len(w.NAMES)) and w.NAMES[-2:]==("remaining_day","usdc"),
            "Wrong shifted feature shape")
    x[0,:,:,-2]=(1-(offset+3*np.arange(n))[:,None]/288).astype(np.float32)
    return x[0]


def check_history(pred):
    n=DAYS.index("2026-12-01")
    with np.load(PRIOR,allow_pickle=False) as z:
        mask=z["t"]>=m.stamp(DAYS[0])
        m.check(np.array_equal(z["t"][mask],a.DATE[:n]),"Missing original scores")
        known=z["USDC"][mask]
        np.testing.assert_array_equal(pred[:n,:LIMIT+1:3],known)
    rows85=rows(m.BASE/"reports/filter85/signals.csv")
    wanted=[(r["decision"],r["asset"]) for r in rows85]
    items=[]
    for j,t in np.argwhere(known.max(2)>30):
        items.append((f"{DAYS[j]} {t//4:02d}:{(t%4)*15:02d}",m.ASSETS[known[j,t].argmax()]))
    m.check(items==wanted,"Original proposals do not match")
    return dict(observations=int(known.size),proposals=len(wanted))


def proposals(x):
    m.check(x.shape[1:]==(LIMIT+1,len(m.ASSETS)) and np.isfinite(x).all(),"Bad forecast dimensions")
    keep=np.zeros((len(x),o.N,len(m.ASSETS)))
    keep[:,:LIMIT+1]=np.where(x>30.,x,0.)
    result={"five":keep}
    for offset,key in enumerate(ARMS[1:]):
        only=np.zeros_like(keep)
        only[:,offset::3]=keep[:,offset::3]
        result[key]=only
    return result


def run():
    ROOT.mkdir(exist_ok=True,parents=True)
    obs.load()
    initial=sources()
    ready=a.verified()
    ledger=o.inventory()
    m.check(tuple(w.ASSETS)==m.ASSETS and LIMIT==279 and len(DAYS)==539,"Wrong universe")
    def candles(day):
        batch=[]
        for asset in m.ASSETS:
            data,stamp=m.candles(day,asset)
            m.check(stamp==ledger[day,asset][1],"Changed candles")
            batch.append(data)
        return np.stack(batch)
    previous=candles(m.DAYS[0])
    pred=np.full((len(DAYS),LIMIT+1,len(m.ASSETS)),np.nan)
    meta={}
    for period in sorted({quarter(day) for day in DAYS}):
        frozen,meta[period]=models(period)
        indices=[j for j,day in enumerate(DAYS) if quarter(day)==period]
        batch=[[],[],[]]
        for j in indices:
            current=candles(DAYS[j])
            panel=np.concatenate((previous,current),axis=1)
            for offset in range(3):
                batch[offset].append(inputs(panel,offset))
            previous=current
        for offset,block in enumerate(batch):
            x=np.stack(block)
            scores=obs.score(x,*frozen)
            for h in (0,len(block)-1):
                for t in (0,4,len(block[h])-1):
                    single=obs.score(x[h:h+1,max(0,t-4):t+1],*frozen)[0,-1]
                    np.testing.assert_array_equal(single,scores[h,t])
            pred[indices,offset::3]=scores
        print(period,len(indices),flush=True)
    verified=check_history(pred)
    signals=proposals(pred)
    counts={arm:int((v.max(2)>0).sum()) for arm,v in signals.items()}
    m.check(sources()==initial and ready==a.verified(),"Source changed")
    digest=train95.save(ROOT/"scores.npz",days=DAYS,assets=m.ASSETS,values=pred)
    result=dict(source=initial,ready=ready,models=meta,history=verified,counts=counts,digest=digest)
    m.atomic(ROOT/"verified.json",json.dumps(result,indent=2))
    print(verified,counts)


def load():
    info=a.ready94.load(ROOT/"verified.json")
    path=ROOT/"scores.npz"
    m.check(info["ready"]==a.verified() and info["source"]==sources() and info["digest"]==m.digest(path),
            "Stale forecasts")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==DAYS and tuple(z["assets"])==m.ASSETS,"Bad clock")
        return proposals(z["values"])


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"clocks102.lock") as locked:
        if locked:
            run()
