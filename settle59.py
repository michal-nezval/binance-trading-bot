"""Two-part entry value for ordinary outcomes and unfinished inventory."""
from pathlib import Path
import json
import numpy as np
from walk40 import (PARAMS,ASSETS,FIELDS,CACHE,DAY,END,LAST,OUT as BASE,PLAN,VERSION,atomic,digest,
                    following,lower_priority,months,stamp,utc,save_csv,train_rows,dataset,verify)
from winners51 import corpus,CACHE as EXAMPLES,DATES
from verify40 import check

OUT = Path("reports/settle59")
RAW = OUT/"without_risk"
RULES = json.loads(Path("plan59.json").read_text())
RISK = ("remaining_day","volume","trades","flow_hour","atr14")


def sources():
    files = [Path(p) for p in ("settle59.py","plan59.json","walk40.py","winners51.py","periodic27.py")]
    files += [EXAMPLES/"manifest.json",BASE/"scores.npz"]
    return {str(p):digest(p) for p in files}


def risk_inputs(x,clock):
    a = x[:,FIELDS.index("asset")].astype(int)
    if not ((a>=0)&(a<len(ASSETS))).all():
        raise ValueError("Invalid asset")
    f = x[:,[FIELDS.index(k) for k in RISK]].astype(float)
    f[:,-1] = np.log(np.maximum(f[:,-1],1e-8))
    return (f[:,:1],np.empty((len(a),0))) if clock else (f,np.eye(len(ASSETS))[a])


def design(x,model):
    f,asset = risk_inputs(x,model["clock"])
    z = np.clip((f-model["mean"])/model["sd"],-5.,5.)
    return np.column_stack((np.ones(len(z)),z,asset))


def logistic(x):
    return np.exp(-np.logaddexp(0.,-x))


def fit_risk(x,labels,clock=False):
    y = np.asarray(labels,dtype=float)
    check(len(x)>0 and y.shape==(len(x),) and np.isin(y,[0.,1.]).all(),"Invalid risk labels")
    f,_ = risk_inputs(x,clock)
    sd = f.std(0)
    model = dict(clock=clock,mean=f.mean(0).tolist(),sd=np.where(sd>1e-10,sd,1.).tolist())
    mat = design(x,model)
    base = (y.sum()+.5)/(len(y)+1.)
    b = np.zeros(mat.shape[1])
    b[0] = np.log(base/(1.-base))
    def loss(v):
        z = mat@v
        return (np.logaddexp(0.,z).sum()-y@z+np.logaddexp(0.,v[0])-.5*v[0]+.5*v[1:]@v[1:])
    for _ in range(60):
        p = logistic(mat@b)
        p0 = logistic(b[0])
        grad = mat.T@(p-y)+np.r_[p0-.5,b[1:]]
        hess = mat.T@(mat*(p*(1.-p))[:,None])+np.diag(np.r_[p0*(1.-p0),np.ones(len(b)-1)])
        step = np.linalg.solve(hess,grad)
        if grad@step<1e-11:
            model.update(beta=b.tolist(),base=float(base))
            return model
        current = loss(b)
        for _ in range(40):
            if loss(b-step)<=current-.0001*(grad@step):
                b -= step
                break
            step *= .5
    raise ValueError("Risk regression did not converge")


def predict_risk(x,model):
    return logistic(design(x,model)@model["beta"])


def combine(value,risk,severity):
    if not (np.isfinite(value).all() and np.isfinite(severity) and ((risk>=0)&(risk<=1)).all()):
        raise ValueError("Invalid risk or return")
    return (1-risk)*value+risk*severity


def labels(meta):
    t,x,y = dataset(meta,"USDC")
    with corpus() as data:
        ix = np.searchsorted(data["t"],t)
        np.testing.assert_array_equal(data["t"][ix],t)
        np.testing.assert_array_equal(data["y"][ix],y)
        np.testing.assert_array_equal(data["x"][ix,:,:,:-1],x)
        return t,x,y,data["residual"][ix]


def main():
    import lightgbm as lgb
    lower_priority()
    before = sources()
    check(digest(BASE/"scores.npz")==RULES["control"] and
          digest(EXAMPLES/"manifest.json")==RULES["manifest"],"Baseline changed")
    RAW.mkdir(parents=True,exist_ok=True)
    meta = verify()
    t,x,y,residual = labels(meta)
    u,z,_ = dataset(meta,"USDT")
    shape = (len(DATES),LAST,len(ASSETS))
    both = ("USDC","USDT")
    out = {k:np.full(shape,np.nan) for k in (*both,"risk","clock","base","severity","USDT_risk")}
    raw = {q:np.full(shape,np.nan) for q in both}
    records,models = [],{}
    for m in months(PLAN["start"][:7],END):
        start,stop = stamp(m+"-01"),stamp(following(m)+"-01")
        fit = train_rows(t,start)
        X = x[fit].reshape(-1,len(FIELDS))
        target,bad = y[fit].ravel(),residual[fit].ravel()
        ds = lgb.Dataset(X[~bad],label=target[~bad],feature_name=list(FIELDS),categorical_feature=["asset"])
        model = lgb.train(PARAMS,ds,num_boost_round=100)
        path = OUT/f"value-{m}.txt"
        model.save_model(str(path))
        stored = lgb.Booster(model_file=str(path))
        severity = float(target[bad].mean()) if bad.any() else -10000.
        full,clock = fit_risk(X,bad),fit_risk(X,bad,True)
        models[m] = dict(full=full,clock=clock,severity=severity,sha=digest(path))
        use = (DATES>=start)&(DATES<stop)
        out["base"][use] = full["base"]
        out["severity"][use] = severity
        for q,dates,values in (("USDC",t,x),("USDT",u,z)):
            ids = (dates>=start)&(dates<stop)
            np.testing.assert_array_equal(dates[ids],DATES[use])
            data = values[ids].reshape(-1,len(FIELDS))
            value = stored.predict(data,num_threads=2).reshape(-1,LAST,len(ASSETS))
            risk = predict_risk(data,full).reshape(value.shape)
            if q=="USDC":
                out["clock"][use] = predict_risk(data,clock).reshape(value.shape)
            out["risk" if q=="USDC" else "USDT_risk"][use] = risk
            raw[q][use] = value
            out[q][use] = combine(value,risk,severity)
        records.append([m,utc(int(t[fit][0]))[:10],utc(int(t[fit][-1]))[:10],len(target),int(bad.sum()),
                        severity,int((raw["USDC"][use].max(2)>0).sum()),int((out["USDC"][use].max(2)>0).sum())])
        print(*records[-1],flush=True)
    check(before==sources() and all(np.isfinite(v).all() for v in [*out.values(),*raw.values()]),"Invalid run")
    save_csv(OUT/"models.csv","month first last examples residual severity_bp value_proposals priced_proposals",records)
    atomic(OUT/"risk.json",json.dumps(models,indent=2))
    for folder,pred in ((RAW,raw),(OUT,out)):
        file = folder/"scores.npz"
        np.savez_compressed(file,t=DATES,**pred)
        atomic(folder/"training.json",json.dumps(dict(spec=RULES,params=PARAMS,trees=100,lightgbm=lgb.__version__,
            priced=folder==OUT,sources=VERSION,trainer=before,manifest=digest(CACHE/"manifest.json"),
            scores=digest(file),fields=FIELDS,risk=digest(OUT/"risk.json")),indent=2))


if __name__=="__main__":
    main()
