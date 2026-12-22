"""Reprice and evaluate the frozen historical decisions. No training or order submission."""
from dataclasses import fields
import json
import time

import numpy as np

import account95 as q
import data95 as data
import fit95 as fit
import model95 as a
import performance95 as perf
import tape95 as tape
import train95
from model95 import m,o


OUT=a.OUT/"portfolio"
FILES=("replay95.py","account95.py","tape95.py","performance95.py")
KEYS=tuple((arm,scenario) for arm in a.ARMS for scenario in o.SCENARIOS)


def version():
    return {f:m.digest(m.BASE/f) for f in FILES}


def checked():
    ready=a.verified()
    status=a.ready94.load(a.OUT/"status.json")
    meta=a.ready94.load(a.OUT/"training.json")
    m.check(status["stage"]=="trained" and meta["ready"]==ready and
            meta["inputs"]==train95.version(),"Incomplete or stale model run")
    for name,h in meta["models"].items():
        m.check(m.digest(a.OUT/name)==h,"Changed frozen model")
    for name in ("buy.npz","evaluation.npz"):
        m.check(m.digest(a.CACHE/name)==meta["artifacts"][name],"Changed forecast archive")
    return m.digest(a.OUT/"training.json")


def seller_models(date):
    import lightgbm as lgb
    result={}
    folder=a.OUT/"models"/date
    for arm in a.ARMS:
        key=f"sell-{arm}"
        info=a.ready94.load(folder/f"{key}.json")
        m.check(info["start"]==date and info["task"]=="sell" and info["arm"]==arm and
                info["fit_last"]<info["calibration_first"]<=info["calibration_last"]<date and
                info["spec"]==m.digest(a.PLAN),"Unexpected seller fit")
        frozen=[]
        for objective in ("regression","binary"):
            path=folder/f"{key}-{objective}.txt"
            m.check(m.digest(path)==info["models"][path.name],"Unexpected weights")
            model=lgb.Booster(model_file=str(path))
            m.check(model.feature_name()==list(fit.names("sell",arm)),"Wrong feature order")
            frozen.append(model)
        result[arm]=fit.Estimator(*frozen,a.Calibration(**info["calibration"]))
    return result


def predictions():
    with np.load(a.CACHE/"buy.npz",allow_pickle=False) as z:
        m.check(tuple(z["days"])==tape.TEST and tuple(z["assets"])==m.ASSETS,
                "Buy forecasts and execution clock differ")
        result={arm:tuple(z[arm+"_"+name] for name in ("expected","probability","prior"))
                for arm in a.ARMS}
        m.check(all(x.shape==(len(tape.TEST),o.N,data.WIDTH) for block in result.values() for x in block),
                "Unexpected prediction shape")
    return result


def account_pass(archive,records,scores,accounts,progress):
    models=None
    for j,day in enumerate(tape.TEST):
        if day in a.SPEC["sell_folds"]:
            models=seller_models(day)
        m.check(models is not None,"No active seller model")
        d=a.DAYS.index(day)
        markets={}
        def market(k):
            if k not in markets:
                asset=m.ASSETS[k]
                dst=tape.path(day,asset)
                markets[k]=tape.read(dst,day,asset,records[dst.name])
            return markets[k]
        for (arm,_,_),acc in accounts.items():
            def forecast(k,t,state):
                ids=np.atleast_1d(data.index(d,t,k))
                mean,prob,prior=fit.predict(archive,models,arm,ids,state)
                return float(mean[0]),float(prob[0]),float(prior[0])
            acc.day(day,*(x[j] for x in scores[arm]),market,forecast)
        if j%10==0 or j+1==len(tape.TEST):
            progress(day)


def simulate(archive,records,scores,progress):
    accounts={}
    for arm,scenario in KEYS:
        accounts[arm,scenario,"standard"]=q.Account(arm,scenario)
        accounts[arm,scenario,"unhalted"]=q.Account(arm,scenario,protected=False,diagnostics=False)
    account_pass(archive,records,scores,accounts,lambda d:progress("standard",d))
    reduced={}
    for arm,scenario in KEYS:
        daily=accounts[arm,scenario,"standard"].daily
        top=tuple(sorted(daily,key=daily.get,reverse=True)[:3])
        reduced[arm,scenario,"ex3"]=q.Account(arm,scenario,excluded=top,diagnostics=False)
    account_pass(archive,records,scores,reduced,lambda d:progress("ex3",d))
    accounts.update(reduced)
    return accounts


def reference_checks(accounts):
    """Only compare after the account has finished. The label file cannot select trades."""
    counts={}
    with np.load(a.CACHE/"evaluation.npz",allow_pickle=False) as z:
        m.check(tuple(z["days"])==tape.TEST and tuple(z["assets"])==m.ASSETS,"Bad comparison grid")
        for arm in a.ARMS:
            ref=z[arm]
            matched=0
            for d,minute,asset,_,_,_,budget,_,net in accounts[arm,"normal","standard"].orders:
                if budget==q.f.TICKET:
                    expected=ref[tape.TEST.index(d),minute//q.f.STEP,m.ASSETS.index(asset)]
                    m.check(abs(expected-net)<1e-8,"Portfolio disagrees with identical reference ticket")
                    matched+=1
            counts[arm]=matched
    return counts


def ledgers(accounts):
    columns=[field.name for field in fields(q.Trade) if field.name not in ("marks","forecasts")]
    daily,orders,trades,sales=[],[],[],[]
    for key,acc in accounts.items():
        daily.extend([*key,day,value] for day,value in acc.daily.items())
        orders.extend([*key,*row] for row in acc.orders)
        for day,minute,asset,ticket,trade in acc.ledger:
            trades.append([*key,day,minute,asset,ticket,*[getattr(trade,k) for k in columns]])
        sales.extend([*key,*row] for row in acc.sales)
    files={}
    for name,header,rows in (
            ("days","day net",daily),
            ("orders","day minute asset expected probability prior budget filled net",orders),
            ("trades","day minute asset budget "+" ".join(columns),trades),
            ("sales","day minute asset at score probability prior advantage",sales)):
        path=OUT/f"{name}.csv"
        m.save_csv(path,"arm scenario variant "+header,rows)
        files[path.name]=m.digest(path)
    return files


def run():
    training=checked()
    records=tape.manifest()
    source=version()
    status=dict(start=time.time())
    OUT.mkdir(exist_ok=True,parents=True)
    def progress(stage,day=""):
        m.check(version()==source,"Replay code changed")
        status.update(stage=stage,day=day,updated=time.time())
        m.atomic(OUT/"status.json",json.dumps(status,indent=2))
        print(stage,day,flush=True)
    progress("loading")
    try:
        accounts=simulate(data.Archive(),records,predictions(),progress)
        report=perf.compare(accounts)
        report.update(benchmark=perf.benchmark(),matches=reference_checks(accounts),
                      files=ledgers(accounts),code=source,training=training,
                      tape=m.digest(tape.OUT/"manifest.json"))
        m.check(training==checked() and records==tape.manifest(),"Changed evaluation inputs")
        m.atomic(OUT/"result.json",json.dumps(report,indent=2,allow_nan=False))
        progress("done")
    except Exception as exc:
        status.update(stage="failed",issue=str(exc)[:360],updated=time.time())
        m.atomic(OUT/"status.json",json.dumps(status,indent=2))
        raise


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"replay95.lock") as locked:
        if locked:
            run()
