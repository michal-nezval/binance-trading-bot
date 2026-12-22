"""Learn stop probability and conditional sale advantages on first distress only."""
import json
import numpy as np
import alerts124 as v
from alerts124 import a,m,d,u,ROOT,NAMES
from performance95 import bootstrap

TASKS=("risk","stopped","other")
FIELDS=("risk","stopped","other","gain","prior")


def version():
    return dict(v.version(),**{k:m.digest(m.BASE/k) for k in ("model124.py","performance95.py",
                "reports/alerts124/examples.json")})


def targets(y):
    stop=y[:,0].astype(bool)
    gain=(y[:,2]-y[:,3])/y[:,1]
    return stop,gain


def fit(x,y,start):
    import lightgbm as lgb
    cfg=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1)
    rounds=cfg.pop("trees")
    folder=ROOT/start
    folder.mkdir(exist_ok=True,parents=True)
    stop,delta=targets(y)
    hashes={}
    for task,mask in zip(TASKS,(np.ones(len(x),bool),stop,~stop),strict=True):
        target=stop*1. if task=="risk" else delta
        m.check(mask.any() and x.shape==(len(y),len(NAMES)),"Missing class")
        ds=lgb.Dataset(x[mask],label=target[mask],feature_name=list(NAMES),categorical_feature=["asset"])
        obj="binary" if task=="risk" else "regression"
        model=lgb.train(dict(cfg,objective=obj),ds,num_boost_round=rounds)
        path=folder/(task+".txt")
        model.save_model(str(path))
        hashes[task]=m.digest(path)
    return hashes


def combine(p,stopped,other):
    return p*stopped+(1.-p)*other


class Model:
    def __init__(self,start,hashes):
        import lightgbm as lgb
        self.models={}
        for task in TASKS:
            path=ROOT/start/(task+".txt")
            m.check(m.digest(path)==hashes[task],"Wrong model")
            model=lgb.Booster(model_file=str(path))
            m.check(model.feature_name()==list(NAMES),"Bad schema")
            self.models[task]=model

    def predict(self,x,key):
        return self.models[key].predict(x,num_threads=4 if len(x)>1000 else 1)

    def evaluate(self,x,scale):
        p=scale.apply(self.predict(x,"risk"))
        stopped=self.predict(x,"stopped")
        other=self.predict(x,"other")
        gain=combine(p,stopped,other)
        return np.column_stack((p,stopped,other,gain,np.full(len(p),scale.prior)))


def by_day(di,value,n):
    count=np.bincount(di,minlength=n)
    return np.bincount(di,weights=value,minlength=n)/np.maximum(count,1)


def metrics(day,y,out,test):
    p,stopped,other,gain,prior=out.T
    event,actual=targets(y)
    sell=gain>0
    m.check(len(y)>0 and np.isfinite(out).all() and
            ((day>=test.start)&(day<test.stop)).all(),"Bad forecast")
    days=test.stop-test.start
    offset=day-test.start
    count=len(np.unique(offset))
    def bounds(values):
        daily=by_day(offset,values,days)
        return bootstrap(daily/count,np.zeros(days))["vs_cash"]
    # Each day with an alert receives equal weight. Zero days remain in calendar for blocks.
    advantage=(y[:,2]-y[:,3])*sell
    gap=(prior-event)**2-(p-event)**2
    groups={}
    for k,mask in (("sell",sell),("keep",~sell),("stopped",event),("other",~event)):
        group=dict(rows=int(mask.sum()))
        if mask.any():
            group.update(p=float(p[mask].mean()),stop_rate=float(event[mask].mean()),
                         expected_bp=float(gain[mask].mean()*10000),actual_bp=float(actual[mask].mean()*10000),
                         mean_usdc=float((y[mask,2]-y[mask,3]).mean()))
        groups[k]=group
    return dict(rows=len(y),days=count,sales=int(sell.sum()),stop_rate=float(event.mean()),
                brier=float(np.mean((p-event)**2)),baseline=float(np.mean((prior-event)**2)),
                brier_gain=bounds(gap),vs_hold=bounds(advantage),vs_all=bounds(advantage-y[:,2]+y[:,3]),
                residual=int((np.where(sell,y[:,4],y[:,5])<0).sum()),groups=groups)


def run():
    code=version()
    ix,x,y=v.read()
    day=ix[:,0]
    def rows(sl):
        return slice(*np.searchsorted(day,[sl.start,sl.stop]))
    predictions=np.full((len(day),len(FIELDS)),np.nan)
    folds={}
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        tr,c,te=map(rows,(train,cal,test))
        m.check(day[tr.stop-1]+1<day[c.start] and day[c.stop-1]+1<day[te.start],"Label leak")
        hashes=fit(x[tr],y[tr],start)
        model=Model(start,hashes)
        scale=a.calibrate(model.predict(x[c],"risk"),y[c,0])
        predictions[te]=model.evaluate(x[te],scale)
        diag=metrics(day[te],y[te],predictions[te],test)
        folds[start]=dict(hashes=hashes,scale=vars(scale),rows=int(tr.stop-tr.start),stops=int(y[tr,0].sum()),
            train_last=a.DAYS[train.stop-1],cal_last=a.DAYS[cal.stop-1],test_last=a.DAYS[test.stop-1],metrics=diag)
        print(start,diag["rows"],diag["sales"],diag["vs_hold"],flush=True)
    test=slice(u.START,len(a.DAYS))
    active=rows(test)
    full=metrics(day[active],y[active],predictions[active],test)
    m.check(version()==code and np.isnan(predictions[:active.start]).all(),"Changed inputs")
    path=ROOT/"predictions.npz"
    sha=d.train95.save(path,index=ix[active],pred=predictions[active],fields=FIELDS)
    meta=dict(code=code,sha=sha,folds=folds,full=full,
              passed=not full["residual"] and all(full[key]["low"]>0 for key in ("vs_hold","vs_all")))
    m.atomic(ROOT/"fit.json",json.dumps(meta,allow_nan=False,indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
