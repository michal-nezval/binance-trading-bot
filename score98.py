"""Reprice directional forecasts on verified tapes. Read evaluation labels only after simulation."""
import json
import numpy as np

import direction98 as d
from direction98 import ROOT,tape,m,o,a
import account95 as q
import performance95 as perf
from attribution96 import fixed


ARMS=("split","direct")


def load(name,info,fields):
    path=ROOT/(name+".npz")
    m.check(info[name]==m.digest(path),"Changed forecasts or labels")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==tape.TEST and tuple(z["assets"])==m.ASSETS
                and np.array_equal(z["minutes"],d.CLOCK),"Wrong forecast clock")
        out={k:z[k] for k in fields}
        m.check(all(x.shape==(len(tape.TEST),d.K,d.W) and np.isfinite(x).all()
                    for x in out.values()),"Incomplete grid")
        return out


def signal(forecast):
    m.check(forecast.shape[1:]==(d.K,d.W) and np.isfinite(forecast).all(),"Bad forecast shape")
    scores=np.zeros((len(forecast),o.N,d.W))
    scores[:,:d.K]=forecast-d.MINIMUM
    return scores


def hour(asset,slot,state):
    return fixed("hour",slot,state)


def simulate(scores,records,excluded=None):
    accounts={}
    for arm in ARMS:
        for scenario in o.SCENARIOS:
            omit=() if excluded is None else excluded[arm,scenario]
            accounts[arm,scenario]=q.Account(arm,scenario,excluded=omit,diagnostics=False)
    # These are regression signals only. The account API's probability columns are unused.
    blank=np.zeros((o.N,d.W))
    for j,day in enumerate(tape.TEST):
        cache={}
        def market(i):
            if i not in cache:
                asset=m.ASSETS[i]
                dst=tape.path(day,asset)
                cache[i]=tape.read(dst,day,asset,records[dst.name])
            return cache[i]
        for (arm,_),acc in accounts.items():
            acc.day(day,scores[arm][j],blank,blank,market,hour)
    return accounts


def describe(forecast,gross,printed):
    m.check(forecast.shape==gross.shape==printed.shape and printed.dtype==bool,"Bad observations")
    def signs(mask):
        valid=mask&(gross!=0)
        if not valid.any():
            return dict(nonflat=0)
        return dict(nonflat=int(valid.sum()),up=float(np.mean(gross[valid]>0)),
                    down=float(np.mean(gross[valid]<0)),
                    correct=float(np.mean(np.sign(forecast[valid])==np.sign(gross[valid]))))
    idx=forecast.argmax(2)[...,None]
    def pick(values):
        return np.take_along_axis(values,idx,axis=-1)[:,:,0]
    leader=pick(gross)
    basket=gross.mean(-1)
    best=pick(forecast)
    edge=best>d.MINIMUM
    def summarize(mask):
        if not mask.any():
            return dict(slots=0,days=0)
        def bp(x):
            return float(x[mask].mean()*10000)
        return dict(slots=int(mask.sum()),days=int(mask.any(axis=1).sum()),predicted_bp=bp(best),
                    observed_bp=bp(leader),basket_bp=bp(basket),lift_bp=bp(leader-basket),
                    beat_cost=float(np.mean(leader[mask]>d.MINIMUM)))
    result=dict(sign=signs(np.ones_like(printed)),printed_sign=signs(printed),
                leader=summarize(np.ones_like(edge)),signal=summarize(edge),
                signal_all_printed=summarize(edge&printed.all(-1)))
    daily=(leader-basket).mean(axis=1)*10000
    interval=perf.bootstrap(daily,np.zeros_like(daily))["vs_cash"]
    result["mean_daily_lift_bp"]={k:v/len(daily) for k,v in interval.items()}
    return result


def compare(accounts,ex3):
    passed=True
    report={}
    for scenario in o.SCENARIOS:
        arms={}
        for arm in ARMS:
            reg=accounts[arm,scenario]
            other=ex3[arm,scenario]
            m.check(tuple(reg.daily)==tuple(other.daily)==tape.TEST and
                    tuple(sorted(reg.daily,key=reg.daily.get,reverse=True)[:3])==other.excluded,
                    "Mismatched calendar")
            arms[arm]=dict(standard=reg.summary(),ex3=other.summary(),omitted=other.excluded)
        primary=arms["split"]
        bounds=perf.bootstrap(*(list(accounts[k,scenario].daily.values()) for k in ARMS))
        bounds["vs_direct"]=bounds.pop("vs_price")
        ok=all(primary[k]["net"]>0 and not primary[k]["halt"] and not primary[k]["residual"]
               for k in ("standard","ex3")) and primary["standard"]["active_days"]>=d.SPEC["minimum_days"]
        if scenario=="normal":
            ok=ok and all(r["low"]>0 for r in bounds.values())
        report[scenario]=dict(arms=arms,bounds=bounds,passed=ok)
        passed=passed and ok
    return report,passed


def ledgers(main,alternate):
    orders,trades,days=[],[],[]
    for name,group in (("standard",main),("ex3",alternate)):
        for (arm,scenario),acc in group.items():
            key=arm,scenario,name
            for day,minute,asset,score,_,_,budget,filled,net in acc.orders:
                orders.append((*key,day,minute,asset,score+d.MINIMUM,budget,filled,net))
            for day,minute,asset,budget,t in acc.ledger:
                m.check(t.trigger<=minute+d.HOLD and (t.reason=="risk" or t.trigger==minute+d.HOLD),
                        "Unexpected hold length")
                trades.append((*key,day,minute,asset,budget,t.first,t.trigger,t.sale,t.last,
                               "hour" if t.reason=="model" else t.reason,t.qty,t.paid,t.left,
                               t.gross,t.fees,t.slip,t.net))
            days.extend((*key,day,value) for day,value in acc.daily.items())
    files={}
    for stem,header,rows in (("orders","minute asset gross_estimate budget filled net",orders),
             ("trades","minute asset budget first trigger sale last reason qty paid left gross fees slip net",trades),
             ("days","net",days)):
        path=ROOT/(stem+".csv")
        m.save_csv(path,"arm scenario variant day "+header,rows)
        files[stem]=m.digest(path)
    return files


def run():
    info=a.ready94.load(ROOT/"fit.json")
    m.check(info["ready"]==a.verified() and info["code"]==d.version() and info["threshold"]==d.MINIMUM,
            "Unverified experiment")
    for past,test in d.folds():
        day=a.DAYS[test.start]
        fold=info["folds"][day]
        m.check(fold["fit_end"]==a.DAYS[past.stop-1] and fold["end"]==a.DAYS[test.stop-1] and
                set(fold["models"])=={"basket","relative","direct"} and
                all(m.digest(ROOT/day/(k+".txt"))==v for k,v in fold["models"].items()),"Bad weights")
    code={k:m.digest(m.BASE/k) for k in ("account95.py","attribution96.py","score98.py","performance95.py")}
    x=load("signals",info,ARMS)
    scores={k:signal(v) for k,v in x.items()}
    records=tape.manifest()
    accounts=simulate(scores,records)
    excluded={k:tuple(sorted(v.daily,key=v.daily.get,reverse=True)[:3]) for k,v in accounts.items()}
    ex3=simulate(scores,records,excluded)
    scenarios,passed=compare(accounts,ex3)
    files=ledgers(accounts,ex3)
    labels=load("labels",info,("gross","printed"))
    stats={arm:describe(x[arm],**labels) for arm in ARMS}
    m.check(records==tape.manifest() and info==a.ready94.load(ROOT/"fit.json") and
            all(h==m.digest(m.BASE/k) for k,h in code.items()),"Changed simulation")
    report=dict(scenarios=scenarios,passed=passed,diagnostics=stats,files=files,code=code,
                training=m.digest(ROOT/"fit.json"),tape=m.digest(tape.OUT/"manifest.json"))
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))
    for k,v in accounts.items():
        print(k,len(v.ledger),round(v.cash-q.INITIAL,2),v.halt)


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"score98.lock") as locked:
        if locked:
            run()
