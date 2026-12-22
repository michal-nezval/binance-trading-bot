"""Chronological seller paths and out-of-time buyer forecasts for experiment 95."""
import json
import time

import numpy as np

import data95 as data
import fit95 as fit
import model95 as a
import positions95 as positions
from model95 import m,o


FILES=("train95.py","data95.py","fit95.py","positions95.py","model95.py","plan95.json",
       "ready94.py","outcomes93.py","fills93.py","plan40.json","signals93.py","book94.py")


def version():
    return {f:m.digest(m.BASE/f) for f in FILES}


def save(path,**values):
    tmp=path.with_suffix(".part")
    with tmp.open("wb") as stream:
        np.savez(stream,**values)
    tmp.replace(path)
    return m.digest(path)


def policy_labels(archive,models,period,arm,batch_days=14):
    """Run each alternative independently. No label enters the prediction callback."""
    shape=(period.stop-period.start,data.WIDTH,o.N)
    net=np.full(shape,np.nan)
    sale=np.zeros(shape,np.int16)
    for left in range(period.start,period.stop,batch_days):
        right=min(period.stop,left+batch_days)
        pairs=[(d,k) for d in range(left,right) for k in range(data.WIDTH)]
        days,asset=np.asarray(pairs,dtype=np.int64).T
        arrays=[archive.outcome(*key) for key in pairs]
        batch={k:np.stack([v[k] for v in arrays]) for k in ("qty","paid","price","net","deadline")}
        del arrays
        def action(rows,t,state):
            ids=data.index(days[rows],t,asset[rows])
            return fit.predict(archive,models,arm,ids,state,False)[0]
        chosen,cash=positions.batch_exits("normal",archive.marks[days,asset],batch,action)
        sale[days-period.start,asset]=chosen
        net[days-period.start,asset]=cash
    m.check(np.isfinite(net).all() and (net[sale==0]==0).all(),"Bad dynamic sale targets")
    return sale,net


def seller(archive,progress):
    examples=data.seller_examples(archive)
    result={}
    first=a.folds("sell")[0].test.start
    shape=(len(a.DAYS)-first,data.WIDTH,o.N)
    paths={arm:np.full(shape,np.nan) for arm in a.ARMS}
    for fold in a.folds("sell"):
        models={}
        for arm in a.ARMS:
            progress("sell_fit",fold.start,arm)
            models[arm]=fit.fit(archive,examples,"sell",arm,fold)
            progress("sell_paths",fold.start,arm)
            chosen,net=policy_labels(archive,models,fold.test,arm)
            dest=slice(fold.test.start-first,fold.test.stop-first)
            m.check(np.isnan(paths[arm][dest]).all(),"Duplicate seller fold")
            paths[arm][dest]=net
            path=a.CACHE/f"sales-{arm}-{fold.start}.npz"
            result[path.name]=save(path,days=a.DAYS[fold.test],assets=m.ASSETS,requests=chosen,net=net)
    m.check(all(np.isfinite(v).all() for v in paths.values()),"Missing reference purchases")
    return paths,result


def buyer(archive,paths,progress):
    first=a.folds("buy")[0].test.start
    n=len(a.DAYS)-first
    shape=(n,o.N,data.WIDTH)
    fields=("expected","probability","prior","outcome")
    values={(arm,k):np.full(shape,np.nan) for arm in a.ARMS for k in fields}
    labels={arm:data.buyer_examples(paths[arm]) for arm in a.ARMS}
    for fold in a.folds("buy"):
        models={}
        for arm in a.ARMS:
            progress("buy_fit",fold.start,arm)
            models[arm]=fit.fit(archive,labels[arm],"buy",arm,fold)
            test=fold.test
            ids=data.index(*np.ogrid[test.start:test.stop,:o.N,:data.WIDTH])
            forecast,prob,prior=fit.predict(archive,models,arm,ids.ravel())
            dest=slice(test.start-first,test.stop-first)
            for key,arr in zip(fields[:3],(forecast*o.f.TICKET,prob,prior),strict=True):
                values[arm,key][dest]=arr.reshape(ids.shape)
            # Evaluation outcomes stay in a separate file from actionable forecasts.
            base=a.folds("sell")[0].test.start
            realized=paths[arm][test.start-base:test.stop-base]
            values[arm,"outcome"][dest]=realized.transpose(0,2,1)
    m.check(all(np.isfinite(v).all() for v in values.values()),"Incomplete forecast")
    info=dict(days=a.DAYS[first:],assets=m.ASSETS)
    scores={f"{arm}_{key}":v for (arm,key),v in values.items() if key!="outcome"}
    labels={arm:values[arm,"outcome"] for arm in a.ARMS}
    files={"buy.npz":save(a.CACHE/"buy.npz",**info,**scores),
           "evaluation.npz":save(a.CACHE/"evaluation.npz",**info,**labels)}
    diagnostics={}
    for arm in a.ARMS:
        day=np.broadcast_to(np.arange(n)[:,None,None],shape)
        p=values[arm,"probability"]
        won=labels[arm]>0
        prior=values[arm,"prior"]
        diagnostics[arm]=a.reliability(p,won,prior,day)
        high=p>=.75
        diagnostics[arm]["at_least_75"]=dict(count=int(high.sum()),days=int(np.unique(day[high]).size),
              fraction=float(won[high].mean()) if high.any() else None)
    m.atomic(a.OUT/"buyer-reliability.json",json.dumps(diagnostics,indent=2))
    return files


def run():
    ready=a.verified()
    initial=version()
    a.OUT.mkdir(exist_ok=True,parents=True)
    a.CACHE.mkdir(exist_ok=True,parents=True)
    status=dict(start=time.time())
    def progress(stage,date="",arm=""):
        m.check(initial==version() and ready==a.verified(),"Source changed in training")
        status.update(stage=stage,date=date,arm=arm,updated=time.time())
        m.atomic(a.OUT/"status.json",json.dumps(status,indent=2))
        print(stage,date,arm,flush=True)
    try:
        progress("loading")
        archive=data.Archive()
        paths,files=seller(archive,progress)
        files.update(buyer(archive,paths,progress))
        weights={}
        for task in ("sell","buy"):
            for fold in a.folds(task):
                for arm in a.ARMS:
                    root=a.OUT/"models"/fold.start
                    title=f"{task}-{arm}"
                    for extension in (".json","-binary.txt","-regression.txt"):
                        path=root/(title+extension)
                        weights[str(path.relative_to(a.OUT))]=m.digest(path)
        progress("saving")
        m.atomic(a.OUT/"training.json",json.dumps(dict(ready=ready,inputs=initial,artifacts=files,
                 models=weights,diagnostics=m.digest(a.OUT/"buyer-reliability.json")),indent=2))
        progress("trained")
    except Exception as exc:
        status.update(stage="failed",issue=str(exc)[:360],updated=time.time())
        m.atomic(a.OUT/"status.json",json.dumps(status,indent=2))
        raise


if __name__=="__main__":
    m.lower_priority()
    a.verified()
    with m.single_instance(m.ROOT/"train95.lock") as locked:
        if locked:
            run()
