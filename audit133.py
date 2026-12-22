"""Independent decision, model and account checks with leave-one-day-out sensitivity."""
import csv
from collections import defaultdict
import json
import numpy as np
from score133 import ROOT,ref,m,a,h,SC,ARMS,WINDOWS,OUTLIER,version,s


def rows(name):
    with (ROOT/name).open(newline="") as src:
        return list(csv.DictReader(src))


def calendar():
    # Reconstruct the four strategies from their earlier clocks without using slot aliases.
    signals=defaultdict(dict)
    forecasts={r["day"]:r for r in rows("forecasts.csv")}
    base=a.ready94.load(ROOT/"fit.json")["base"]
    for day,entries in ref.schedule().items():
        if "broad2" not in entries:
            continue
        if entries["broad2"]==entries.get("broad3"):
            m.check(day not in forecasts,"Already deep")
            signals[day]={arm:entries["broad2"] for arm in ARMS}
            continue
        r=forecasts.pop(day)
        for arm in ARMS:
            key=arm
            if arm in h.MODELS:
                key="broad2" if float(r[arm])<=base else "broad3"
            if key in entries:
                signals[day][arm]=entries[key]
    m.check(not forecasts,"Unknown warnings")
    return signals


def forecast_review(report):
    fit=a.ready94.load(ROOT/"fit.json")
    training=[]
    for r in rows("training.csv"):
        y=int(0<int(r["later"])-int(r["minute"])<=60)
        m.check(y==int(r["target"]) and r["day"] in h.TRAIN,"Training target mismatch")
        training.append((r["day"],int(r["minute"]),r["asset"],*(float(r[k]) for k in h.FIELDS),int(r["later"]),y))
    pred=rows("forecasts.csv")
    x=np.array([[float(r[k]) for k in h.FIELDS] for r in pred])
    data=ref.schedule()
    y=np.array([int(data[r["day"]].get("broad3",(1500,))[0]-int(r["minute"])<=60) for r in pred])
    models,base=h.fit(training)
    m.check(models==fit["models"] and base==fit["base"],"Training mismatch")
    diag=report["periods"]["combined"]["diagnostics"]
    result={}
    for arm in h.MODELS:
        params=models[arm]
        beta=np.array(params["coef"])
        scaled=(x[:,:len(beta)-1]-params["mean"])/params["sd"]
        p=1/(1+np.exp(-beta[0]-scaled@beta[1:]))
        np.testing.assert_allclose(p,[float(r[arm]) for r in pred],atol=1e-12,rtol=0.)
        flag=p>base
        m.check(int(flag.sum())==diag[arm]["alerts"] and int(y[flag].sum())==diag[arm]["tp"]
                and abs(np.mean((p-y)**2)-diag[arm]["brier"])<1e-10,"Bad classification")
        daily=np.zeros(len(h.DAYS))
        for r,v,t in zip(pred,p,y,strict=True):
            daily[h.DAYS.index(r["day"])]=((base-t)**2-(v-t)**2)/len(y)
        result[arm]=dict(brier_improvement=s.bootstrap(daily,np.zeros_like(daily))["vs_cash"])
    baseline=np.array([float(r["risk"]) for r in pred])>base
    changes=[]
    for i,rec in enumerate(training):
        reduced,threshold=h.fit(training[:i]+training[i+1:])
        alert=h.predict(reduced,x)[0]>threshold
        changes.append(alert!=baseline)
    changes=np.array(changes)
    positives=np.array([r[-1] for r in training],bool)
    result["stability"]=dict(any_change=int(changes.any(0).sum()),positive_change=int(changes[positives].any(0).sum()),
            worst=int(changes.sum(1).max()),missed_unstable=int((changes.any(0)&(y==1)&~baseline).sum()))
    return result


def accounts(report):
    trades=defaultdict(list)
    daily=defaultdict(dict)
    events={(r["day"],r["arm"]):r for r in rows("events.csv")}
    signals=calendar()
    m.check(len(events)==sum(map(len,signals.values())),"Lost event")
    for (d,arm),r in events.items():
        m.check(signals[d][arm]==(int(r["minute"]),m.ASSETS.index(r["asset"])),"Wrong asset")
    for file in ("orders.csv","daily.csv"):
        for r in rows(file):
            key=tuple(r[k] for k in ("window","scenario","arm","sample"))
            if file=="orders.csv":
                trades[key].append(r)
            else:
                m.check(r["day"] not in daily[key],"Duplicate day")
                daily[key][r["day"]]=float(r["net"])
    checked=0
    for w,days in WINDOWS.items():
        result=report["periods"][w]
        for sc in SC:
            for arm in ARMS:
                rec=result["scenarios"][sc]["arms"][arm]
                full=daily[w,sc,arm,"standard"]
                m.check(sorted(full,key=full.get,reverse=True)[:3]==rec["omitted"],"Wrong omitted dates")
                for tag,skip in (("standard",[]),("ex3",rec["omitted"]),("without_oct10",[OUTLIER])):
                    if tag=="without_oct10" and OUTLIER not in days:
                        continue
                    key=w,sc,arm,tag
                    net=dict.fromkeys(days,0.)
                    txs=trades.pop(key)
                    cash=10000.
                    expected=[d for d in days if d not in skip and (d,arm) in events]
                    m.check([t["day"] for t in txs]==expected,"Wrong dates or halt")
                    for t in txs:
                        d=t["day"]
                        source=events[d,arm]
                        m.check(t["minute"]==source["minute"] and t["asset"]==source["asset"] and
                                abs(min(125.,cash*.0125)-float(t["cap"]))<1e-8,"Wrong order")
                        net[d]=float(t["net"])
                        cash+=net[d]
                    obs=daily.pop(key)
                    m.check(tuple(obs)==tuple(days) and len(txs)==rec[tag]["submitted"] and
                            sum(t["filled"]=="True" for t in txs)==rec[tag]["filled"] and
                            abs(sum(net.values())-rec[tag]["net"])<1e-7,"Ledger mismatch")
                    np.testing.assert_allclose(list(net.values()),list(obs.values()),atol=1e-8,rtol=0.)
                    checked+=1
    m.check(not daily and not trades,"Unexpected accounts")
    return checked


def run():
    path=ROOT/"result.json"
    info=a.ready94.load(path)
    m.check(info["code"]==version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad results")
    report=dict(accounts=accounts(info),warnings=forecast_review(info),source=m.digest(path),code=m.digest(m.BASE/"audit133.py"))
    m.atomic(ROOT/"audit.json",json.dumps(report,indent=2))
    print(report)


if __name__=="__main__":
    m.lower_priority()
    run()
