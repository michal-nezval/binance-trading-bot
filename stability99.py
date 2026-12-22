"""A two-factor check of daily context and overlapping training observations."""
import json
import numpy as np

import score98 as s
from direction98 import a,m,tape


d=s.d
ROOT=m.BASE/"reports/stability99"
SPEC=json.loads((m.BASE/"plan99.json").read_text())
TREND=a.panel.s.TREND
CONTROL="full_dense"
NAMES=(CONTROL,"intraday_dense","full_hourly","intraday_hourly")


def keep_columns(names,intraday):
    drop=set(TREND)|{prefix+k for k in TREND for prefix in ("median_","btc_")}
    return [i for i,k in enumerate(names) if not intraday or k not in drop]


def training_mask(days,hourly):
    if not hourly:
        return np.ones((days,d.K),bool)
    return (np.arange(d.K)[None,:]-np.arange(days)[:,None]*5)%12==0


def variants(folder,x,labels,past,test):
    common,risk,scale=d.design(x[:test.stop])
    target=labels[past]
    benchmark=target.mean(axis=-1)
    response=(target-benchmark[...,None])/risk[past]
    results={}
    for key in NAMES[1:]:
        intraday=key.startswith("intraday")
        mask=training_mask(len(target),key.endswith("hourly"))
        path=folder/key
        path.mkdir(exist_ok=True,parents=True)
        def train(name,features,y,columns):
            ids=keep_columns(columns,intraday)
            train_x=features[past][mask]
            now=features[test]
            if intraday:
                train_x=np.take(train_x,ids,axis=-1)
                now=np.take(now,ids,axis=-1)
            return d.fit_one(name,path,train_x,y[mask],now,tuple(columns[i] for i in ids))
        market,h1=train("basket",common,benchmark/scale[past],d.COMMON)
        rel,h2=train("relative",x,response,d.LOCAL)
        pred=d.combine(market*scale[test],rel*risk[test])
        meta=dict(slots=int(mask.sum()),basket=h1,relative=h2)
        results[key]=(pred,meta)
        print(a.DAYS[test.start],key,meta["slots"],flush=True)
    return results


def control(x,info,predictions):
    """Verify every primary forecast of 98 before using it as a control."""
    import lightgbm as lgb
    table=[]
    counts=np.zeros(len(tape.TEST),int)
    common,risk,scale=d.design(x[d.START:])
    for past,test in d.folds():
        day=a.DAYS[test.start]
        period=slice(test.start-d.START,test.stop-d.START)
        fold=info["folds"][day]
        m.check(fold["fit_end"]==a.DAYS[past.stop-1],"Wrong control dates")
        def load(name,columns):
            file=d.ROOT/day/(name+".txt")
            m.check(m.digest(file)==fold["models"][name],"Wrong reference model")
            model=lgb.Booster(model_file=str(file))
            m.check(model.feature_name()==list(columns),"Control predictors changed")
            return model
        basket=load("basket",d.COMMON)
        relative=load("relative",d.LOCAL)
        z=common[period].reshape(-1,len(d.COMMON))
        raw=basket.predict(z,num_threads=4).reshape(scale[period].shape)
        local=relative.predict(x[test].reshape(-1,len(d.LOCAL)),num_threads=4).reshape(risk[period].shape)
        asset=local*risk[period]
        expected=raw*scale[period]
        rebuilt=expected[...,None]+asset-asset.mean(-1,keepdims=True)
        np.testing.assert_allclose(rebuilt,predictions[period],atol=1e-14,rtol=0.)
        accepted=predictions[period].max(-1)>d.MINIMUM
        counts[period]=accepted.sum(axis=1)
        for i in np.flatnonzero(accepted.any(axis=1)):
            contrib=basket.predict(common[period][i],pred_contrib=True,num_threads=4)
            np.testing.assert_allclose(contrib.sum(1),raw[i],atol=1e-10)
            bp=contrib[:,:-1]*scale[period][i,:,None]*10000
            row=[a.DAYS[test.start+i],int(accepted[i].sum()),float(10000*expected[i].mean())]
            for name in TREND:
                row.append(float(bp[:,[d.COMMON.index(k+name) for k in ("btc_","median_")]].sum(1).mean()))
            table.append(row)
    m.check(int(counts.sum())==sum(r[1] for r in table),"Missing contributions")
    m.save_csv(ROOT/"context.csv","day signals mean_market_bp "+" ".join(TREND),table)


def diagnostic(x,y,live):
    counts=(x.max(-1)>d.MINIMUM).sum(1)
    byquarter={}
    for _,test in d.folds():
        rows=slice(test.start-d.START,test.stop-d.START)
        byquarter[a.DAYS[test.start]]=s.describe(x[rows],y[rows],live[rows])
    return dict(all=s.describe(x,y,live),quarters=byquarter,top_three=int(np.sort(counts)[-3:].sum()))


def account_test(signals):
    records=tape.manifest()
    original=a.ready94.load(d.ROOT/"result.json")
    outcomes={}
    daily=[]
    trades=[]
    for key in NAMES[1:]:
        scores={"split":s.signal(signals[key]),"direct":s.signal(signals[CONTROL])}
        main=s.simulate(scores,records)
        omissions={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in main.items()}
        alternate=s.simulate(scores,records,omissions)
        report,ok=s.compare(main,alternate)
        for scenario,row in report.items():
            ref=original["scenarios"][scenario]["arms"]["split"]
            check=row["arms"].pop("direct")
            m.check(check["standard"]==ref["standard"] and check["ex3"]==ref["ex3"]
                    and list(check["omitted"])==ref["omitted"],"Control failed reproduction")
            row["bounds"]["vs_control"]=row["bounds"].pop("vs_direct")
            row["account"]=row.pop("arms")["split"]
            for variant,group in (("standard",main),("ex3",alternate)):
                acc=group["split",scenario]
                daily.extend((key,scenario,variant,date,net) for date,net in acc.daily.items())
                for day,minute,asset,budget,t in acc.ledger:
                    trades.append((key,scenario,variant,day,minute,asset,budget,t.trigger,t.last,
                                   t.paid,t.gross,t.fees,t.slip,t.net,t.left))
        outcomes[key]=dict(scenarios=report,passed=ok)
    m.save_csv(ROOT/"days.csv","arm scenario variant day net",daily)
    m.save_csv(ROOT/"trades.csv","arm scenario variant day minute asset budget trigger last paid gross fees slip net left",trades)
    m.check(records==tape.manifest(),"Changed prints")
    return outcomes


def run():
    ROOT.mkdir(exist_ok=True,parents=True)
    files=("plan99.json","stability99.py","score98.py","reports/direction98/fit.json",
           "reports/direction98/result.json")
    code={f:m.digest(m.BASE/f) for f in files}
    fit=a.ready94.load(d.ROOT/"fit.json")
    report=a.ready94.load(d.ROOT/"result.json")
    m.check(fit["ready"]==a.verified() and d.version()==fit["code"] and
            report["training"]==m.digest(d.ROOT/"fit.json") and report["tape"]==m.digest(tape.OUT/"manifest.json")
            and all(m.digest(m.BASE/f)==h for f,h in report["code"].items()),"Control changed")
    signals={CONTROL:s.load("signals",fit,["split"])["split"]}
    x=d.predictors()
    control(x,fit,signals[CONTROL])
    labels,live=d.targets()
    ref=s.load("labels",fit,["gross","printed"])
    np.testing.assert_array_equal(labels[d.START:],ref["gross"])
    np.testing.assert_array_equal(live[d.START:],ref["printed"])
    for name in NAMES[1:]:
        signals[name]=np.full_like(signals[CONTROL],np.nan)
    model_info={}
    for past,test in d.folds():
        day=a.DAYS[test.start]
        dest=slice(test.start-d.START,test.stop-d.START)
        model_info[day]={}
        for name,(pred,info) in variants(ROOT/day,x,labels[:past.stop],past,test).items():
            signals[name][dest]=pred
            model_info[day][name]=info
    saved=d.train95.save(ROOT/"predictions.npz",days=tape.TEST,minutes=d.CLOCK,assets=m.ASSETS,**signals)
    accounts=account_test(signals)
    metrics={key:diagnostic(value,labels[d.START:],live[d.START:]) for key,value in signals.items()}
    for key,stats in metrics.items():
        print(key,stats["all"]["signal"],stats["top_three"])
        if key!=CONTROL:
            print([row["account"]["standard"]["net"] for row in accounts[key]["scenarios"].values()])
    m.check(all(m.digest(m.BASE/f)==v for f,v in code.items()) and d.version()==fit["code"],"Source changed")
    outputs={k:m.digest(ROOT/k) for k in ("trades.csv","days.csv","context.csv")}
    result=dict(source=code,models=model_info,signals=saved,diagnostics=metrics,accounts=accounts,
                outputs=outputs,passed=accounts[SPEC["primary"]]["passed"])
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"stability99.lock") as locked:
        if locked:
            run()
