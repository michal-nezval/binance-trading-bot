"""Reproduce the buy grid from saved weights and separate ranking from timing.

All comparisons are isolated reference tickets, including missed entries at zero.
They overlap, so their sum would not be a portfolio return.
"""
import json
import numpy as np

import review95 as review
from review95 import replay,m,a,o,tape


def scoring(info,weights,features):
    mean=weights[0].predict(features,num_threads=4)
    win=weights[1].predict(features,num_threads=4)
    cal=info["calibration"]
    prior=np.full(len(win),cal["prior"])
    if cal["slope"]==0:
        return mean,prior,prior
    win=np.clip(win,1e-6,1-1e-6)
    logits=cal["intercept"]+cal["slope"]*np.log(win/(1-win))
    return mean,1/(1+np.exp(-np.clip(logits,-40.,40.))),prior


def verify(scores):
    """Use calendar days and column slices independently of the training indexer."""
    import lightgbm as lgb
    x,b=replay.data.load_inputs()
    def calendar(arr):
        return arr.reshape(len(a.DAYS),288,len(m.ASSETS),-1)[:,:o.N]
    prices,levels=calendar(x),calendar(b)
    used=np.isfinite(levels[-len(tape.TEST):,:,:,0])
    arrived=[]
    counts={}
    for fold in a.folds("buy"):
        days=a.DAYS[fold.test]
        start=len(arrived)
        m.check(days==tape.TEST[start:start+len(days)],"Buy model date mismatch")
        arrived.extend(days)
        period=slice(start,len(arrived))
        p=prices[fold.test]
        book=levels[fold.test]
        risk=np.maximum(a.SPEC["risk_floor"],p[:,:,:,a.PRICE.index("atr14")].astype(float))
        for source in a.ARMS:
            mask=used[period] if source=="book" else np.ones(risk.shape,bool)
            path=a.OUT/"models"/fold.start
            info=a.ready94.load(path/f"buy-{source}.json")
            review.verify_dates(info,fold,"buy",source)
            weights=[]
            for kind in ("regression","binary"):
                file=path/f"buy-{source}-{kind}.txt"
                m.check(m.digest(file)==info["models"][file.name],"Changed model")
                weights.append(lgb.Booster(model_file=str(file)))
            columns=a.PRICE+(a.BOOK if source=="book" else ())
            m.check(all(w.feature_name()==list(columns) for w in weights),"Invalid column order")
            features=p[mask] if source=="price" else np.column_stack((p[mask],book[mask]))
            counts[fold.start+"-"+source]=len(features)
            if not len(features):
                continue
            value,prob,prior=scoring(info,weights,features)
            actual=(value*risk[mask]*o.f.TICKET,prob,prior)
            for i,computed in enumerate(actual):
                np.testing.assert_allclose(scores[source][i][period][mask],computed,rtol=1e-11,atol=1e-12)
                if source=="price":
                    missing=~used[period]
                    # Check the two stored branches exactly. The alternative logit
                    # expression above can differ by one rounding step.
                    np.testing.assert_array_equal(scores["book"][i][period][missing],
                                                  scores["price"][i][period][missing])
    m.check(tuple(arrived)==tape.TEST,"Unverified period")
    return used,counts


def compare(scores,outcomes,available):
    expected,prob,_=scores
    m.check(expected.shape==outcomes.shape==available.shape==prob.shape and
            np.isfinite(outcomes).all(),"Bad matched outcomes")
    best=np.argmax(expected,axis=2,keepdims=True)
    def pick(values):
        return np.take_along_axis(values,best,axis=2)[:,:,0]
    positive=pick(expected)>0
    baseline=outcomes.mean(2)
    realized=pick(outcomes)
    def summary(mask):
        if not mask.any():
            return dict(slots=0,days=0)
        def average(values):
            return float(values[mask].mean())
        return dict(slots=int(mask.sum()),days=int(mask.any(1).sum()),forecast=average(pick(expected)),
                    selected=average(realized),uniform=average(baseline),lift=average(realized-baseline),
                    p=average(pick(prob)),won=average(realized>0),book_valid=average(pick(available)))
    return dict(all=summary(np.ones_like(positive)),positive=summary(positive),
                positive_all_books=summary(positive&available.all(2)))


def run():
    result=replay.OUT/"result.json"
    audit=a.ready94.load(replay.OUT/"review.json")
    m.check(m.digest(result)==audit["result"] and a.ready94.load(result)["training"]==replay.checked(),
            "Unreviewed simulation")
    scores=replay.predictions()
    used,counts=verify(scores)
    report=dict(review=m.digest(replay.OUT/"review.json"),checked=counts,days=len(tape.TEST),
                available=int(used.sum()),missing=int((~used).sum()),ticket=o.f.TICKET)
    with np.load(a.CACHE/"evaluation.npz",allow_pickle=False) as src:
        m.check(tuple(src["days"])==tape.TEST and tuple(src["assets"])==m.ASSETS,"Bad labels")
        for arm in a.ARMS:
            report[arm]=compare(scores[arm],src[arm],used)
    m.atomic(replay.OUT/"selection.json",json.dumps(report,indent=2,allow_nan=False))
    print(report)


if __name__=="__main__":
    m.lower_priority()
    run()
