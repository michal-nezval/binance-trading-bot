"""Independently recover stop labels from closed prices, models and paired journals."""
import csv
import json
import numpy as np
import score125 as r
from score125 import e,ROOT,m,a,STEP,u,K,o,CLOCK


def label_check(y):
    archive=e.src.data.Archive()
    hashes=a.ready94.load(m.OUT/"verified.json")["files"]
    count=0
    hold=e.src.H*STEP
    delay=o.f.rates("normal")[0]
    start=np.arange(K)*STEP+delay
    sc=o.SCENARIOS.index("normal")
    for month in sorted({day[:7] for day in a.DAYS}):
        days=[day for day in m.DAYS if day[:7]==month]
        for k,asset in enumerate(m.ASSETS):
            path=m.CACHE/f"{asset}USDC-{month}.npz"
            m.check(m.digest(path)==hashes[path.name],"Changed minute prices")
            with np.load(path,allow_pickle=False) as src:
                m.check(src["days"].tolist()==days and tuple(src["columns"])==m.COLUMNS,"Date drift")
                close=src["values"][...,m.COLUMNS.index("close")].copy()
            for idx,day in enumerate(days):
                if day==m.DAYS[0]:
                    continue
                di=a.DAYS.index(day)
                raw=archive.outcome(di,k)
                paid=raw["paid"][sc,:K]
                price=raw["price"][sc,:K]
                # Independently use the minimum closed mark of the entire eligible interval.
                floor=np.lib.stride_tricks.sliding_window_view(close[idx],hold-delay)[start].min(axis=1)
                actual=np.where(paid>0,(floor<=price*(1-o.f.PLAN["stop"])).astype(int),-1)
                np.testing.assert_array_equal(y[di,:,k],actual)
                count+=K
    m.check(count==y.size,"Incomplete entry checks")
    return count


def verify_models(y,out,fit):
    price,depth=e.src.data.load_inputs()
    shape=len(a.DAYS),288,e.d.W,-1
    x=np.concatenate((price,depth),axis=1).reshape(shape)[:,:K][:,:,:,u.IDS]
    n=0
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        item=fit["folds"][start]
        m.check(item["last"]==a.DAYS[train.stop-1] and item["cal_last"]==a.DAYS[cal.stop-1]
                and item["train"]==(y[train]>=0).sum() and train.stop+1==cal.start
                and cal.stop+1==test.start,"Bad chronology")
        mask=y[cal]>=0
        testout=out[test.start-u.START:test.stop-u.START]
        np.testing.assert_array_equal(testout[...,2],x[test,...,e.ATR])
        m.check((testout[...,3]==np.median(x[cal,...,e.ATR].astype(float))).all(),"Incorrect cutoff")
        for j,arm in enumerate(e.ARMS):
            spec=item["models"][arm]
            model=e.load(start,arm,spec["hash"])
            raw=model.predict(e.features(x[cal][mask],arm),num_threads=4)
            scale=a.calibrate(raw,y[cal][mask])
            m.check(vars(scale)==spec["scale"],"Incorrect calibration")
            expected=scale.apply(model.predict(e.features(x[test],arm),num_threads=4))
            np.testing.assert_allclose(testout[...,j].ravel(),expected,atol=1e-14,rtol=0.)
            n+=len(expected)
    m.check(n==out[...,0].size*2,"Missing predictions")
    return n


def journals(result,out):
    with (ROOT/"orders.csv").open(newline="") as src:
        orders=list(csv.DictReader(src))
    with (ROOT/"daily.csv").open(newline="") as src:
        daily=list(csv.DictReader(src))
    paths,_,_=r.base.inputs()
    p=paths["consensus"]
    checked=0
    for sc in o.SCENARIOS:
        for arm in r.ARMS:
            for tag in ("all","ex3"):
                def matches(row):
                    return (row["scenario"],row["arm"],row["sample"])==(sc,arm,tag)
                info=result["accounts"][sc]["arms"][arm]
                summary=info[tag]
                net=dict.fromkeys(CLOCK,0.)
                count=0
                for row in filter(matches,orders):
                    day=row["day"]
                    di=CLOCK.index(day)
                    t=int(row["minute"])//STEP
                    k=m.ASSETS.index(row["asset"])
                    prob,atr,value,median,_=out[di,t,k]
                    m.check((arm=="original" or (arm=="model" and prob<=atr)
                            or (arm=="volatility" and value<=median)) and
                            (p[di,t]>=.60).sum()>=4 and p[di,t].argmax()==k and
                            (tag=="all" or day not in info["omitted"]),"Rejected entry")
                    net[day]+=float(row["net"])
                    count+=1
                rows=list(filter(matches,daily))
                m.check([r["day"] for r in rows]==list(CLOCK) and abs(sum(net.values())-summary["net"])<1e-7
                        and count==summary["submitted"],"Bad account")
                np.testing.assert_allclose(list(net.values()),[float(row["net"]) for row in rows],atol=1e-8,rtol=0.)
                checked+=count
    m.check(checked==len(orders) and len(daily)==18*len(CLOCK),"Extra entries")
    return checked


def run():
    result=a.ready94.load(ROOT/"result.json")
    m.check(result["code"]==r.version() and all(m.digest(ROOT/k)==h for k,h in result["files"].items()),
            "Changed scores")
    y=e.src.read()
    out,fit=e.read()
    n=verify_models(y,out,fit)
    orders=journals(result,out)
    print(n,orders,flush=True)
    total=label_check(y)
    report=dict(labels=total,forecasts=n,orders=orders,accounts=18,code=m.digest(m.BASE/"audit125.py"),
                source=m.digest(ROOT/"result.json"))
    m.atomic(ROOT/"audit.json",json.dumps(report,indent=2))
    print(report)


if __name__=="__main__":
    m.lower_priority()
    run()
