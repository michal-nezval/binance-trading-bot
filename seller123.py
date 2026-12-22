"""Learn the liquidation advantage relative to a fixed four-hour continuation."""
import json
import numpy as np
import data95 as data
import positions95 as pos
import separate116 as u
from separate116 import a,m,o,d,K

ROOT=m.BASE/"reports/seller123"
H=48
NAMES=tuple(u.NAMES)+pos.STATE
ATR=NAMES.index("atr14")
SEED=a.SPEC["settings"]["seed"]
FILES=("seller123.py","plan123.json","positions95.py","data95.py","model95.py","separate116.py",
       "reports/long122/audit.json","reports/long122/result.json","reports/long122/orders.csv")


def version():
    return {f:m.digest(m.BASE/f) for f in FILES}


def schedule(day,k):
    rng=np.random.default_rng([SEED,int(day.replace("-","")),k,123])
    return rng.integers(1,H,size=K)


def samples(marks,raw,ages):
    m.check(len(ages)==K and ((ages>=1)&(ages<H)).all() and K-1+H==o.N,"Bad ages")
    s=o.SCENARIOS.index("normal")
    i=np.arange(K)
    valid=(raw["qty"][s,i]>0)&((i+ages)*o.f.STEP<raw["deadline"][s,i])
    b=i[valid]
    age=ages[valid]
    t=b+age
    paid,qty,px=(raw[key][s,b] for key in ("paid","qty","price"))
    path=marks[np.minimum(b[:,None]+np.arange(H-1),t[:,None]-1)]
    state=pos.position(age,t,paid,qty,px,marks[t-1],path.max(1),path.min(1))
    net=raw["net"][s]
    y=(net[o.position(b,t)]-net[o.position(b,b+H)])/paid
    m.check(np.isfinite(y).all(),"Missing settlement")
    return t,state,y


def predictors():
    return np.concatenate(data.load_inputs(),axis=1)[:,u.IDS].copy(order="C")


def assemble(archive):
    ids,states,values=[],[],[]
    for di,day in enumerate(a.DAYS):
        for k in range(d.W):
            t,state,y=samples(archive.marks[di,k],archive.outcome(di,k),schedule(day,k))
            ids.append(data.index(di,t,k))
            states.append(state)
            values.append(y)
        if di%100==99:
            print("Loaded",di+1,flush=True)
    index=np.concatenate(ids)
    x=np.concatenate((archive.price[index],archive.levels[index]),axis=1)[:,u.IDS]
    x=np.ascontiguousarray(np.column_stack((x,np.concatenate(states))))
    m.check(x.shape==(len(index),len(NAMES)) and not np.isinf(x).any(),"Bad features")
    return index//data.PER_DAY,x,np.concatenate(values)


def risk(x):
    return np.maximum(x[:,ATR].astype(float),a.SPEC["risk_floor"])


def fit(x,y,folder):
    import lightgbm as lgb
    cfg=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1)
    rounds=cfg.pop("trees")
    folder.mkdir(exist_ok=True,parents=True)
    out={}
    for task,target in (("binary",(y>0).astype(np.int32)),("regression",y/risk(x))):
        ds=lgb.Dataset(x,label=target,feature_name=list(NAMES),categorical_feature=["asset"])
        model=lgb.train(dict(cfg,objective=task),ds,num_boost_round=rounds)
        path=folder/(task+".txt")
        model.save_model(str(path))
        out[task]=m.digest(path)
    return out


class Seller:
    def __init__(self,start,hashes):
        import lightgbm as lgb
        self.models={}
        for task in ("binary","regression"):
            path=ROOT/start/(task+".txt")
            m.check(m.digest(path)==hashes[task],"Model mismatch")
            model=lgb.Booster(model_file=str(path))
            m.check(model.feature_name()==list(NAMES),"Bad input order")
            self.models[task]=model

    def predict(self,x,task):
        return self.models[task].predict(x,num_threads=4 if len(x)>1000 else 1)

    def evaluate(self,x,scale):
        p=scale.apply(self.predict(x,"binary"))
        ev=self.predict(x,"regression")*risk(x)
        return p,ev


def decide(p,ev):
    return (p>.50)&(ev>0.)


def quality(y,p,ev,prior):
    action=decide(p,ev)
    m.check(len(y)>0 and p.shape==ev.shape==y.shape,"Bad test rows")
    win=y>0
    return dict(n=len(y),brier=float(np.mean((p-win)**2)),baseline=float(np.mean((prior-win)**2)),
                predicted=float(p.mean()),actual=float(win.mean()),sells=int(action.sum()),
                mean_ev=float(ev.mean()),mean_actual=float(y.mean()),
                sell_ev=float(ev[action].mean()) if action.any() else None,
                sell_actual=float(y[action].mean()) if action.any() else None,
                sell_win=float(win[action].mean()) if action.any() else None)


def run():
    code=version()
    archive=data.Archive()
    days,x,y=assemble(archive)
    del archive
    m.check(np.all(np.diff(days)>=0) and len(NAMES)==115,"Unsorted samples")
    folds={}
    def rows(sl):
        return slice(*np.searchsorted(days,[sl.start,sl.stop]))
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        tr,c,te=map(rows,(train,cal,test))
        m.check(days[tr.stop-1]+1<days[c.start] and days[c.stop-1]+1<days[te.start],"Missing embargo")
        hashes=fit(x[tr],y[tr],ROOT/start)
        model=Seller(start,hashes)
        scale=a.calibrate(model.predict(x[c],"binary"),y[c]>0)
        p,ev=model.evaluate(x[te],scale)
        diag=quality(y[te],p,ev,scale.prior)
        folds[start]=dict(hashes=hashes,scale=vars(scale),rows=len(y[tr]),fit_last=a.DAYS[train.stop-1],
                          cal_last=a.DAYS[cal.stop-1],last=a.DAYS[test.stop-1],quality=diag)
        print(start,diag,flush=True)
    m.check(code==version(),"Mixed inputs")
    m.atomic(ROOT/"fit.json",json.dumps(dict(code=code,ready=a.verified(),folds=folds),indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
