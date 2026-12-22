"""Historical diagnostic. Veto a high predicted probability of a protective exit."""
from dataclasses import asdict
import json
import numpy as np

import review95 as review
from review95 import a,m,o,q,tape,replay


ROOT=m.BASE/"reports/risk97"
SPEC=json.loads((m.BASE/"plan97.json").read_text())


def stopped(request,deadline,price,close):
    filled=price>0
    m.check(np.array_equal(request>0,filled),"Seller and fill disagree")
    when=request*o.f.STEP
    breach=(deadline<o.f.END)|(close<=price*(1-o.f.PLAN["stop"]))
    return filled & breach & (deadline<=when)


def examples(archive):
    start=a.folds("buy")[0].fit.start
    shape=(len(a.DAYS),o.N,len(m.ASSETS))
    filled,hit=np.zeros(shape,bool),np.zeros(shape,bool)
    k=o.SCENARIOS.index("normal")
    manifest=a.ready94.load(a.OUT/"training.json")["artifacts"]
    for fold in a.folds("sell"):
        path=a.CACHE/f"sales-book-{fold.start}.npz"
        m.check(m.digest(path)==manifest[path.name],"Changed seller history")
        with np.load(path,allow_pickle=False) as src:
            m.check(tuple(src["days"])==a.DAYS[fold.test] and tuple(src["assets"])==m.ASSETS,
                    "Unaligned history")
            requests=src["requests"]
        for j,d in enumerate(range(fold.test.start,fold.test.stop)):
            for i in range(len(m.ASSETS)):
                data=archive.outcome(d,i)
                price=data["price"][k]
                filled[d,:,i]=price>0
                hit[d,:,i]=stopped(requests[j,i],data["deadline"][k],price,archive.marks[d,i,-1])
    m.check(filled[start:].any(axis=(1,2)).all() and not filled[:start].any(),"Missing fill period")
    return filled,hit


def fit(archive,ids,filled,hit,fold,arm):
    import lightgbm as lgb
    def sample(period):
        indices=ids[period]
        keep=filled[period].copy()
        if arm=="book":
            keep &= archive.available[indices]
        return archive.x(indices[keep],arm),hit[period][keep].astype(np.int32)
    cfg=dict(a.SPEC["settings"],force_col_wise=True,deterministic=True,verbosity=-1,objective="binary")
    n=cfg.pop("trees")
    x,y=sample(fold.fit)
    m.check(0<y.sum()<len(y),"No risk examples")
    ds=lgb.Dataset(x,label=y,feature_name=list(replay.fit.names("buy",arm)),categorical_feature=["asset"])
    model=lgb.train(cfg,ds,num_boost_round=n)
    path=ROOT/f"{fold.start}-{arm}.txt"
    model.save_model(str(path))
    model=lgb.Booster(model_file=str(path))
    z,target=sample(fold.calibration)
    c=a.calibrate(model.predict(z,num_threads=4),target)
    info=dict(last_fit=a.DAYS[fold.fit.stop-1],last_calibration=a.DAYS[fold.calibration.stop-1],
              fit=len(y),stops=int(y.sum()),calibration=asdict(c),sha=m.digest(path))
    return model,c,info


def forecast(archive,filled,hit):
    ids=replay.data.index(*np.ogrid[:len(a.DAYS),:o.N,:len(m.ASSETS)])
    p,baseline=np.full(ids.shape,np.nan),np.full(ids.shape,np.nan)
    meta={}
    for fold in a.folds("buy"):
        view=ids[fold.test]
        m.check(a.DAYS[fold.calibration.stop-1]<fold.start and np.isnan(p[fold.test]).all(),
                "Overlapping prediction blocks")
        for arm in a.ARMS:
            model,c,info=fit(archive,ids,filled,hit,fold,arm)
            mask=archive.available[view]==(arm=="book")
            if mask.any():
                x=archive.x(view[mask],arm)
                p[fold.test][mask]=c.apply(model.predict(x,num_threads=4))
                baseline[fold.test][mask]=c.prior
            meta[fold.start+"-"+arm]=info
            print(fold.start,arm,info["fit"],info["stops"],flush=True)
    test=slice(-len(tape.TEST),None)
    m.check(np.isfinite(p[test]).all() and np.isfinite(baseline[test]).all(),"Missing predictions")
    return p[test],baseline[test],meta


def veto(scores,risk):
    m.check(risk.shape==scores.shape and ((risk>=0)&(risk<=1)).all(),"Invalid stop probabilities")
    winner=scores.argmax(-1)
    selected=np.take_along_axis(risk,winner[...,None],axis=-1)[...,0]
    blocked=(scores.max(-1)>0)&(selected>=SPEC["veto"])
    output=scores.copy()
    output[blocked]=0
    return output,blocked


def simulate(archive,records,scores):
    accounts={}
    for scenario in o.SCENARIOS:
        accounts["book",scenario,"standard"]=q.Account("book",scenario,diagnostics=False)
    replay.account_pass(archive,records,scores,accounts,lambda *_:None)
    alt={}
    for key,acc in accounts.items():
        removed=tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3])
        alt[key]=q.Account("book",acc.scenario,diagnostics=False,excluded=removed)
    replay.account_pass(archive,records,scores,alt,lambda *_:None)
    return {key[1]:(acc,alt[key]) for key,acc in accounts.items()}


def run():
    original=a.ready94.load(replay.OUT/"result.json")
    source=m.digest(replay.OUT/"result.json")
    m.check(a.ready94.load(replay.OUT/"review.json")["result"]==source and
            original["training"]==replay.checked() and original["code"]==replay.version() and
            original["tape"]==m.digest(tape.OUT/"manifest.json"),"Invalid source")
    ROOT.mkdir(exist_ok=True,parents=True)
    archive=replay.data.Archive()
    filled,hit=examples(archive)
    p,prior,meta=forecast(archive,filled,hit)
    np.savez(ROOT/"predictions.npz",days=tape.TEST,assets=m.ASSETS,risk=p,baseline=prior)
    filled,hit=filled[-len(p):],hit[-len(p):]
    x,prob,base=replay.predictions()["book"]
    masked,blocked=veto(x,p)
    leaders=(x.max(-1)>0)[:,:,None] & (x.argmax(-1)[:,:,None]==np.arange(x.shape[-1]))
    entered=np.zeros_like(hit)
    observed=np.zeros_like(hit)
    trades=review.read("trades",original)["book","normal","standard"]
    excluded=[]
    for row in trades:
        idx=(tape.TEST.index(row["day"]),int(row["minute"])//o.f.STEP,m.ASSETS.index(row["asset"]))
        entered[idx]=True
        observed[idx]=row["reason"]=="risk"
        if blocked[idx[:2]]:
            excluded.append(float(row["net"]))
    m.check(entered.sum()==len(trades) and (leaders&entered).sum()==entered.sum(),"Unmatched entries")
    diagnostics={}
    for label,mask,y in (("filled",filled,hit),("leaders",leaders&filled,hit),("entries",entered,observed)):
        days=np.nonzero(mask)[0]
        high=(p>=SPEC["veto"])&mask
        stats=a.reliability(p[mask],y[mask],prior[mask],days)
        stats.update(stops=int(y[mask].sum()),flagged=int(high.sum()),caught=int(y[high].sum()),
                     predicted=float(p[mask].mean()))
        diagnostics[label]=stats
        print(label,{k:v for k,v in stats.items() if k!="bands"})
    accounts=simulate(archive,tape.manifest(),{"book":(masked,prob,base)})
    before=review.read("days",original)
    comparison={}
    passed=True
    for scenario,(reg,ex3) in accounts.items():
        daily=before["book",scenario,"standard"]
        m.check(tuple(r["day"] for r in daily)==tuple(reg.daily)==tape.TEST,"Unpaired dates")
        bounds=replay.perf.bootstrap(list(reg.daily.values()),[float(r["net"]) for r in daily])
        bounds["vs_original"]=bounds.pop("vs_price")
        row=dict(standard=reg.summary(),ex3=ex3.summary(),removed=ex3.excluded,bounds=bounds)
        comparison[scenario]=row
        passed &= all(row[key]["net"]>0 and not row[key]["halt"] for key in ("standard","ex3"))
        if scenario=="normal":
            passed &= all(v["low"]>0 for v in bounds.values())
        print(scenario,row["standard"]["filled"],row["standard"]["net"],row["ex3"]["net"])
    report=dict(source=source,plan=m.digest(m.BASE/"plan97.json"),code=m.digest(m.BASE/"risk97.py"),
                models=meta,diagnostics=diagnostics,blocked_slots=int(blocked.sum()),
                predictions=m.digest(ROOT/"predictions.npz"),original_winners_blocked=sum(v>0 for v in excluded),
                original_blocked_net=sum(excluded),reference_stop_differences=int((hit[entered]!=observed[entered]).sum()),
                scenarios=comparison,passed=passed)
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"risk97.lock") as locked:
        if locked:
            run()
