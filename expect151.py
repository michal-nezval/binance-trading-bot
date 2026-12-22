"""Separate execution volume and gross movement from costs, with a direct-net control."""
import json
import numpy as np
import labels151 as src
from labels151 import m,d,ROOT,DAYS,CLOCK,CAP,BUY,SELL,SHAPE

LOAD=d.a.ready94.load
NAMES=tuple(k for k in d.LOCAL if k not in d.a.panel.s.TREND)
FOLDS=d.a.folds("sell")
START=FOLDS[0].test.start
TEST=DAYS[START:]
FIELDS=("factored","direct","prob","base","fill","gross")


def version():
    return dict(src.version(),**{k:m.digest(m.BASE/k) for k in ("expect151.py","reports/hour151/labels.json")})


def labels():
    meta=LOAD(ROOT/"labels.json")
    path=ROOT/"labels.npz"
    m.check(meta["code"]==src.version() and meta["sha"]==m.digest(path),"Changed labels")
    with np.load(path,allow_pickle=False) as z:
        net,paid=z["net"],z["paid"]
        m.check(tuple(z["days"])==DAYS and tuple(z["assets"])==m.ASSETS and np.array_equal(z["clock"],CLOCK)
                and net.shape==paid.shape==SHAPE and np.isfinite(net).all() and
                ((paid>=0)&(paid<=CAP)).all() and (net[paid==0]==0).all(),"Bad outcomes")
    return net,paid


def predictors():
    m.check(d.a.verified() and len(NAMES)==107 and np.array_equal(d.CLOCK[CLOCK//5],CLOCK),"Bad clock")
    raw=d.predictors()[:,4:268]
    x=np.ascontiguousarray(np.take(raw,[d.LOCAL.index(name) for name in NAMES],axis=-1))
    m.check(x.shape==(*SHAPE,len(NAMES)) and not np.isinf(x).any(),"Bad grid")
    return x


def risk(x):
    return np.maximum(x[...,NAMES.index("atr14")].astype(float),d.a.SPEC["risk_floor"])


def gross_target(net,paid,scale):
    # For fills use the return per quote unit actually bought before costs.
    # A miss contributes zero weight to movement, and zero to the fill target.
    ratio=np.divide(net+paid,paid,out=np.zeros_like(net),where=paid>0)
    return np.where(paid>0,(ratio*BUY/SELL-1)/scale,0.)


def combine(fraction,move):
    return CAP*np.clip(fraction,0.,1.)*((1.+move)*SELL/BUY-1.)


def fit(folder,x,net,paid,cal,ycal,test):
    import lightgbm as lgb
    params=dict(d.a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1)
    rounds=params.pop("trees")
    matrix=x.reshape(-1,len(NAMES))
    unseen=test.reshape(-1,len(NAMES))
    meta={}
    def one(name,y,weight=None):
        data=lgb.Dataset(matrix,label=y.ravel(),feature_name=list(NAMES),categorical_feature=["asset"],
                         weight=None if weight is None else weight.ravel())
        binary=name=="prob"
        opts=dict(params,objective="binary" if binary else "regression")
        model=lgb.train(opts,data,num_boost_round=rounds)
        file=folder/(name+".txt")
        model.save_model(str(file))
        frozen=lgb.Booster(model_file=str(file))
        m.check(frozen.feature_name()==list(NAMES),"Bad model schema")
        meta[name]=m.digest(file)
        def pred(values):
            return frozen.predict(values,num_threads=params["num_threads"])
        values=pred(unseen).reshape(test.shape[:-1])
        if binary:
            adjust=d.a.calibrate(pred(cal.reshape(-1,len(NAMES))),ycal.ravel()>0)
            meta["calibration"]=vars(adjust)
            values=adjust.apply(values)
        print(folder.name,name,flush=True)
        return values
    fraction=paid/CAP
    movement=one("gross",gross_target(net,paid,risk(x)),fraction)*risk(test)
    fill=np.clip(one("fill",fraction),0.,1.)
    direct=one("direct",net/CAP)*CAP
    prob=one("prob",(net>0).astype(float))
    base=np.full_like(prob,meta["calibration"]["prior"])
    result=np.stack((combine(fill,movement),direct,prob,base,fill,movement),axis=-1)
    m.check(np.isfinite(result).all(),"Bad forecast")
    return result,meta


def run():
    code=version()
    net,paid=labels()
    x=predictors()
    out=np.full((len(TEST),*SHAPE[1:],len(FIELDS)),np.nan)
    folds={}
    for split in FOLDS:
        a,b,c=split.fit,split.calibration,split.test
        m.check(a.stop+1==b.start and b.stop+1==c.start and b.stop-b.start==45,"Leakage")
        folder=ROOT/split.start
        folder.mkdir(exist_ok=True,parents=True)
        estimates,info=fit(folder,x[a],net[a],paid[a],x[b],net[b],x[c])
        folds[split.start]=dict(fit_end=DAYS[a.stop-1],cal_start=DAYS[b.start],cal_end=DAYS[b.stop-1],
                                last=DAYS[c.stop-1],**info)
        out[c.start-START:c.stop-START]=estimates
    m.check(np.isfinite(out).all() and code==version(),"Missing period or code changed")
    path=ROOT/"signals.npz"
    np.savez(path,days=TEST,clock=CLOCK,assets=m.ASSETS,fields=FIELDS,z=out)
    m.atomic(ROOT/"fit.json",json.dumps(dict(code=code,sha=m.digest(path),folds=folds),indent=2,allow_nan=False))
    print(out.shape,flush=True)


if __name__=="__main__":
    m.lower_priority()
    run()
