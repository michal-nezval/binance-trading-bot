"""Chronological gross-return forecasts. Inputs, training labels and scoring are separate."""
import json
import numpy as np

import data95
import tape95 as tape
import train95
from model95 import m,o
import model95 as a


ROOT=m.BASE/"reports/direction98"
SPEC=json.loads((m.BASE/"plan98.json").read_text())
HOLD=SPEC["hold_minutes"]
CLOCK=np.arange(0,o.f.END-HOLD+1,o.f.STEP)
K=len(CLOCK)
W=len(m.ASSETS)
START=a.DAYS.index(tape.TEST[0])
DELAY,_,BUY,SELL=o.f.rates("normal")
MINIMUM=BUY/SELL-1
LOCAL=a.PRICE+a.BOOK
MASK=[j for j,k in enumerate(a.PRICE) if k!="asset"]
COMMON=tuple(prefix+a.PRICE[j] for prefix in ("median_","btc_") for j in MASK)


def version():
    return {f:m.digest(m.BASE/f) for f in (*train95.FILES,"plan98.json","direction98.py","tape95.py")}


def folds():
    m.check(HOLD==60 and K==271 and DELAY==1 and m.ASSETS[0]=="BTC" and
            a.DAYS[START:]==tape.TEST and SPEC["end"]==a.SPEC["end"] and
            np.all(np.diff(a.DATE)==a.DAY),"Check target and clock")
    starts=[a.DAYS.index(d) for d in SPEC["folds"]]+[len(a.DAYS)]
    m.check(starts[0]==START and np.all(np.diff(starts)>0),"Bad fold bounds")
    for i,j in zip(starts[:-1],starts[1:],strict=True):
        yield slice(0,i-1),slice(i,j)


def returns(minutes):
    """Use a close only for an endpoint with zero prints. Keep an audit mask."""
    m.check(minutes.ndim==3 and minutes.shape[1:]==(1440,len(m.COLUMNS)),"Bad minute data")
    def endpoint(index):
        x=minutes[:,index]
        px,b,v,n=(x[:,:,m.COLUMNS.index(k)] for k in ("close","base","quote","count"))
        exists=n>0
        m.check(np.array_equal(exists,b>0) and np.array_equal(exists,v>0),"Volume mismatch")
        return np.divide(v,b,out=px.copy(),where=exists),exists
    before,left=endpoint(CLOCK+DELAY)
    after,right=endpoint(CLOCK+DELAY+HOLD)
    m.check((before>0).all() and (after>0).all(),"Missing price")
    return after/before-1,left&right


def targets():
    files=a.panel.verified()
    shape=(len(a.DAYS),K,W)
    gross=np.full(shape,np.nan)
    live=np.zeros(shape,bool)
    for month in sorted({d[:7] for d in a.DAYS}):
        days=[d for d in m.DAYS if d[:7]==month]
        skip=int(days[0]==m.DAYS[0])
        first=a.DAYS.index(days[skip])
        for i,asset in enumerate(m.ASSETS):
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==files[path.name],"Changed minute panel")
            with np.load(path,allow_pickle=False) as z:
                m.check(z["days"].tolist()==days and tuple(z["columns"])==m.COLUMNS
                        and z["asset"].item()==asset,"Misaligned endpoint")
                rows=slice(first,first+len(days)-skip)
                gross[rows,:,i],live[rows,:,i]=returns(z["values"][skip:])
    m.check(np.isfinite(gross).all(),"Incomplete labels")
    return gross,live


def predictors():
    raw,book=data95.load_inputs()
    x=np.concatenate((raw,book),axis=1).reshape(len(a.DAYS),288,W,len(LOCAL))[:,:K]
    return x


def design(x):
    m.check(x.ndim==4 and x.shape[2:]==(W,len(LOCAL)),"Wrong local predictors")
    common=np.concatenate((np.median(x[:,:,:,:len(a.PRICE)],axis=2)[:,:,MASK],
                           x[:,:,0,:len(a.PRICE)][:,:,MASK]),axis=-1)
    risk=np.maximum(x[:,:,:,LOCAL.index("atr14")].astype(float),a.SPEC["risk_floor"])
    m.check(np.isfinite(common).all() and np.isfinite(risk).all(),"Broken price data")
    return common,risk,np.median(risk,axis=-1)


def fit_one(key,folder,x,y,test,columns):
    import lightgbm as lgb
    cfg=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1,objective="regression")
    rounds=cfg.pop("trees")
    m.check(x.shape[:-1]==y.shape and x.shape[-1]==len(columns) and np.isfinite(y).all(),
            "Bad target axes")
    samples=lgb.Dataset(x.reshape(-1,len(columns)),label=y.ravel(),feature_name=list(columns),
                         categorical_feature=["asset"] if "asset" in columns else [])
    model=lgb.train(cfg,samples,num_boost_round=rounds)
    path=folder/(key+".txt")
    model.save_model(str(path))
    frozen=lgb.Booster(model_file=str(path))
    m.check(frozen.feature_name()==list(columns),"Feature order changed")
    pred=frozen.predict(test.reshape(-1,len(columns)),num_threads=4).reshape(test.shape[:-1])
    m.check(np.isfinite(pred).all(),"Invalid estimates")
    return pred,m.digest(path)


def combine(basket,relative):
    m.check(relative.shape[:-1]==basket.shape,"Mismatched basket")
    return basket[...,None]+(relative-relative.mean(axis=-1,keepdims=True))


def estimate(folder,history,outcomes,current):
    """Only historical outcomes cross this boundary."""
    common,risk,scale=design(history)
    common_now,risk_now,scale_now=design(current)
    basket=outcomes.mean(axis=-1)
    weights={}
    direct,weights["direct"]=fit_one("direct",folder,history,outcomes/risk,current,LOCAL)
    index,weights["basket"]=fit_one("basket",folder,common,basket/scale,common_now,COMMON)
    relative,weights["relative"]=fit_one("relative",folder,history,
                           (outcomes-basket[...,None])/risk,current,LOCAL)
    return direct*risk_now,combine(index*scale_now,relative*risk_now),weights


def run():
    ready=a.verified()
    code=version()
    ROOT.mkdir(exist_ok=True,parents=True)
    x=predictors()
    y,printed=targets()
    direct=np.full_like(y[START:],np.nan)
    split=np.full_like(direct,np.nan)
    meta={}
    for past,test in folds():
        day=a.DAYS[test.start]
        m.check(a.DATE[past.stop-1]+2*a.DAY==a.DATE[test.start],"Invalid embargo")
        folder=ROOT/day
        folder.mkdir(exist_ok=True)
        dest=slice(test.start-START,test.stop-START)
        direct[dest],split[dest],weights=estimate(folder,x[past],y[past],x[test])
        meta[day]=dict(fit_end=a.DAYS[past.stop-1],end=a.DAYS[test.stop-1],
                       train=y[past].size,evaluate=y[test].size,models=weights)
        print(day,meta[day]["train"],meta[day]["evaluate"],flush=True)
    m.check(np.isfinite([direct,split]).all() and a.verified()==ready and version()==code,
            "Unfinished or changed run")
    clock=dict(days=tape.TEST,minutes=CLOCK,assets=m.ASSETS)
    signals=train95.save(ROOT/"signals.npz",direct=direct,split=split,**clock)
    labels=train95.save(ROOT/"labels.npz",gross=y[START:],printed=printed[START:],**clock)
    result=dict(ready=ready,code=code,folds=meta,signals=signals,labels=labels,threshold=MINIMUM)
    m.atomic(ROOT/"fit.json",json.dumps(result,indent=2))


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"direction98.lock") as locked:
        if locked:
            run()
