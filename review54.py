"""Use public book history to adjust the frozen ungrouped model 53 score."""
from pathlib import Path
import json
import numpy as np
from depth54 import OUT,CACHE,NAMES,ASSETS,STEP,RULES,read,digest,atomic,save_csv,stamp,utc
from bias52 import ungrouped
from winners51 import corpus,NAMES as CANDLES
from ungroup53 import OUT as BASE
from verify40 import check

TRAIN_END = stamp("2026-11-08")
TEST_START = stamp("2026-11-09")


def aligned(t):
    with corpus() as data:
        ix = np.searchsorted(data["t"],t)
        np.testing.assert_array_equal(data["t"][ix],t)
        atr = data["x"][ix,:,:,CANDLES.index("atr14")]
        c,y = data["classes"][ix],data["y"][ix]
    meta = json.loads((BASE/"training.json").read_text())
    check(meta["scores"]==digest(BASE/"scores.npz"),"Changed control")
    with np.load(BASE/"scores.npz",allow_pickle=False) as data:
        ix = np.searchsorted(data["t"],t)
        np.testing.assert_array_equal(data["t"][ix],t)
        rank = data["rank"][ix]
        signal = data["USDC"][ix]
    return c,y,atr,rank,signal


def pairs(t,c,atr,eligible,period):
    label = np.where(eligible & period[:,None,None],c,1)
    sample = list(ungrouped(label,atr,t))
    if not sample:
        raise ValueError("No matching observations")
    w,l = (tuple(ids.T) for ids in np.asarray(sample).transpose(1,0,2))
    check(np.all(w[2]==l[2]) and np.all(w[0]!=l[0]),"Invalid matches")
    return w,l


def fit(delta,offset,penalty):
    # Conditional logistic likelihood for the winner minus the adverse observation.
    # No intercept. Swapping the pair and target leaves the objective unchanged.
    if not np.isfinite(delta).all() or not np.isfinite(offset).all() or penalty<=0:
        raise ValueError("Invalid training panel")
    n,p = delta.shape
    beta = np.zeros(p)
    for _ in range(50):
        z = delta@beta+offset
        prob = np.exp(-np.logaddexp(0.,-z))
        grad = delta.T@(prob-1.)/n+penalty*beta
        if np.max(np.abs(grad))<1e-10:
            return beta
        hess = (delta.T*(prob*(1.-prob)))@delta/n+penalty*np.eye(p)
        beta -= np.linalg.solve(hess,grad)
    raise ValueError("Unconverged fit")


def predictions(x,rank,train):
    w,l = train
    z = np.concatenate((x[w],x[l]))
    mean,sd = z.mean(0),z.std(0)
    scaled = np.clip((x-mean)/np.where(sd>1e-10,sd,1.),-5.,5.)
    delta = scaled[w]-scaled[l]
    offset = rank[w]-rank[l]
    only = fit(delta,np.zeros_like(offset),RULES["penalty"])
    add = fit(delta,offset,RULES["penalty"])
    forecasts = {"original":rank,"book":scaled@only,"combined":rank+scaled@add}
    return forecasts,dict(feature_names=NAMES,mean=mean.tolist(),sd=sd.tolist(),book=only.tolist(),add=add.tolist())


def metric(delta):
    if not len(delta):
        return [0,None,None]
    if not np.isfinite(delta).all():
        raise ValueError("Nonfinite prediction")
    return [len(delta),float(((delta>0)+.5*(delta==0)).mean()),float(np.logaddexp(0.,-delta).mean())]


def daily(sample,labels,ok):
    win = sample[ok & (labels==2)]
    bad = sample[ok & (labels==0)]
    return metric((win[:,None]-bad).ravel())


def main():
    t,x,status = read()
    c,y,atr,rank,signals = aligned(t)
    eligible = status=="ok"
    train,test = t<TRAIN_END,t>=TEST_START
    check(train.sum()==7 and test.sum()>0,"Training and test weeks required")
    fit_ids = pairs(t,c,atr,eligible,train)
    forecasts,model = predictions(x,rank,fit_ids)
    summary,day_rows,coverage,details = [],[],[],[]
    for label,period in (("train",train),("test",test)):
        w,l = pairs(t,c,atr,eligible,period)
        cases = period[:,None,None]&eligible
        coverage.append([label,int(period.sum()),int(period.sum()*np.prod(c.shape[1:])),int(cases.sum()),
            int((cases&(c==2)).sum()),int((cases&(c==0)).sum()),len(w[0]),int((cases&(signals>0)).sum())])
        for name,p in forecasts.items():
            hits = []
            for d in np.flatnonzero(period):
                n,hit,loss = daily(p[d],c[d],eligible[d])
                if n:
                    hits.append(hit)
                day_rows.append([label,utc(int(t[d]))[:10],name,n,hit,loss])
            summary.append([label,name,*metric(p[w]-p[l]),len(hits),float(np.mean(hits)) if hits else None])
        for j in range(len(w[0])):
            a,b = tuple(v[j] for v in w),tuple(v[j] for v in l)
            when = lambda k: utc(int(t[k[0]])+int(k[1])*STEP)
            details.append([label,ASSETS[a[2]],when(a),when(b),y[a],y[b],
                            *[p[a]-p[b] for p in forecasts.values()]])
    save_csv(OUT/"summary.csv","period score pairs hit_rate conditional_loss days daily_auc",summary)
    save_csv(OUT/"days.csv","period day score cross_comparisons auc loss",day_rows)
    save_csv(OUT/"coverage.csv","period days total eligible wins adverse pairs signals53",coverage)
    save_csv(OUT/"matches.csv","period asset win adverse win_bp adverse_bp original_diff book_diff combined_diff",details)
    model.update(plan=RULES,train_days=[utc(int(d))[:10] for d in t[train]],
                 data=digest(CACHE/"manifest.json"),control=digest(BASE/"scores.npz"),code=digest(Path(__file__)))
    atomic(OUT/"model.json",json.dumps(model,indent=2))
    print(coverage,summary)


if __name__=="__main__":
    main()
