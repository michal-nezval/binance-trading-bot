"""Fit point estimates and binary classifiers on historical, audited past blocks only."""
from dataclasses import dataclass,asdict
import json

import numpy as np

import data95 as data
import model95 as a
import positions95 as p
from model95 import m


THREADS=a.SPEC["settings"]["num_threads"]


def names(task,arm):
    m.check(task in ("buy","sell") and arm in a.ARMS,"Unknown forecast")
    return a.PRICE+(a.BOOK if arm=="book" else ())+ (p.STATE if task=="sell" else ())


@dataclass
class Estimator:
    value: object
    win: object
    calibration: a.Calibration

    def apply(self,x,probabilities):
        mean=self.value.predict(x,num_threads=THREADS)
        if not probabilities:
            return mean,None
        raw=self.win.predict(x,num_threads=THREADS)
        return mean,self.calibration.apply(raw)


def fit(archive,examples,task,arm,fold):
    m.check(fold in a.folds(task) and a.verified()==archive.ready,"Invalid fit period")
    import lightgbm as lgb
    settings=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1)
    trees=settings.pop("trees")
    schema=list(names(task,arm))
    x,y,days=data.sample(archive,examples,fold.fit,arm)
    m.check(x.shape==(len(y),len(schema)) and days.max()<fold.calibration.start-1,
            "Training and calibration overlap")
    folder=a.OUT/"models"/fold.start
    folder.mkdir(exist_ok=True,parents=True)
    key=f"{task}-{arm}"
    models=[]
    hashes={}
    # Distinct datasets avoid carrying the earlier objective or labels into binary fitting.
    for objective,target in (("regression",y),("binary",(y>0).astype(np.int32))):
        dataset=lgb.Dataset(x,label=target,feature_name=schema,categorical_feature=["asset"])
        model=lgb.train(dict(settings,objective=objective),dataset,num_boost_round=trees)
        path=folder/f"{key}-{objective}.txt"
        model.save_model(str(path))
        hashes[path.name]=m.digest(path)
        frozen=lgb.Booster(model_file=str(path))
        m.check(frozen.feature_name()==schema,"Wrong frozen feature names")
        models.append(frozen)
        del dataset,model
    stats=dict(task=task,arm=arm,start=fold.start,ready=archive.ready,fit=len(y),
               fit_last=a.DAYS[int(days.max())],models=hashes,config=settings,trees=trees,
               spec=m.digest(a.PLAN),version=lgb.__version__)
    del x,y,days,target
    x,y,days=data.sample(archive,examples,fold.calibration,arm)
    m.check(days.max()<fold.test.start-1,"Calibration overlaps evaluation")
    raw=models[1].predict(x,num_threads=THREADS)
    correction=a.calibrate(raw,y>0)
    stats.update(calibration=asdict(correction),calibration_first=a.DAYS[int(days.min())],
                 calibration_last=a.DAYS[int(days.max())])
    m.atomic(folder/f"{key}.json",json.dumps(stats,indent=2))
    return Estimator(*models,correction)


def predict(archive,estimators,arm,ids,state=None,probabilities=True):
    """Keep every observation. Fallback is chosen solely from the current quote."""
    m.check(arm in a.ARMS and ids.ndim==1,"Unknown prediction arm")
    available=archive.available[ids] if arm=="book" else np.zeros(len(ids),bool)
    mean=np.empty(len(ids))
    prob=np.empty(len(ids)) if probabilities else None
    prior=np.empty(len(ids)) if probabilities else None
    for name,use in (("price",~available),("book",available)):
        if not use.any():
            continue
        model=estimators[name]
        x=archive.x(ids[use],name,None if state is None else state[use])
        values,win=model.apply(x,probabilities)
        mean[use]=values*archive.risk[ids[use]]
        if probabilities:
            prob[use]=win
            prior[use]=model.calibration.prior
    m.check(np.isfinite(mean).all() and (not probabilities or
            ((prob>=0)&(prob<=1)&(prior>=0)&(prior<=1)).all()),"Invalid forecast")
    return mean,prob,prior
