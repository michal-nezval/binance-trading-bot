"""Reproduce the past-only model outputs, clocks and paired decisions from audited purchase marks."""
import csv
import json
import numpy as np
import audit123
import replay124 as r
from replay124 import ref,a,m,o,u,ROOT,v,model,STEP,H,CLOCK


def read():
    result=a.ready94.load(ROOT/"result.json")
    fit=a.ready94.load(ROOT/"fit.json")
    m.check(result["code"]==r.version() and result["sha"]==m.digest(ROOT/"trades.csv") and
            fit["code"]==model.version() and fit["sha"]==m.digest(ROOT/"predictions.npz"),"Changed outputs")
    ix,x,y=v.read()
    with np.load(ROOT/"predictions.npz",allow_pickle=False) as src:
        m.check(tuple(src["fields"])==model.FIELDS and
                np.array_equal(ix[ix[:,0]>=u.START],src["index"]),"Shifted scores")
        return fit,result,ix,x,y,src["pred"]


def check_trades(archive,rows,original,seller,scale):
    features=[]
    expected=[]
    for row in rows:
        day,asset,sc=row["day"],row["asset"],row["scenario"]
        at=int(row["minute"])
        idx=row["cohort"],day,sc,str(at),asset,float(row["cap"])
        base=original.pop(idx)
        di,k=a.DAYS.index(day),m.ASSETS.index(asset)
        m.check(row["filled"]==base["filled"] and float(row["original"])==float(base["net"]) and
                (row["stop"]=="True")==(base["reason"]=="risk"),"Reference drift")
        times=np.arange(at+STEP,int(base["trigger"]),STEP)
        marks=archive.marks[di,k]
        if len(times):
            state=audit123.reconstruct(marks,at,float(base["paid"]),float(base["qty"]),sc,times)
            hits=np.flatnonzero(state[:,v.CHANGE]<=v.DROP)
        else:
            hits=[]
        t=int(times[hits[0]]) if len(hits) else -1
        m.check(t==int(row["alert"]),"First alert mismatch")
        if t<0:
            m.check(row["sell"]=="False" and abs(float(row["original"])-float(row["now"]))<1e-8,"Silent sale")
            continue
        j=ref.data.index(di,t//STEP,k)
        market=np.r_[archive.price[j],archive.levels[j]][u.IDS]
        features.append(np.r_[market,state[hits[0]],240-(t-at)])
        expected.append([float(row[s]) for s in ("risk","stopped","other","gain")])
        m.check((expected[-1][-1]>0)==(row["sell"]=="True"),"Wrong action")
    if features:
        values=seller.evaluate(np.asarray(features,np.float32),scale)
        np.testing.assert_allclose(values[:,:4],expected,atol=1e-12,rtol=0.)
    return len(features)


def concentration(days,pnl):
    counts=np.bincount(days,minlength=len(CLOCK))
    totals=np.bincount(days,weights=pnl,minlength=len(CLOCK))
    rank=np.argsort(-counts,kind="stable")
    keep=rank[20:]
    daily=totals[counts>0]/counts[counts>0]
    return dict(mean_row=float(pnl.mean()),mean_day=float(daily.mean()),days_better=int((daily>0).sum()),
            busiest_20_n=int(counts[rank[:20]].sum()),without_20=float(totals[keep].sum()/counts[keep].sum()))


def run():
    fit,result,ix,x,y,scores=read()
    original={(*key[:-1],float(key[-1])):group["four"] for key,group in r.ev123.read()[0].items()}
    archive=ref.data.Archive()
    with (ROOT/"trades.csv").open(newline="") as stream:
        rows=list(csv.DictReader(stream))
    offset=0
    alerts=0
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        item=fit["folds"][start]
        m.check(item["train_last"]==a.DAYS[train.stop-1] and item["cal_last"]==a.DAYS[cal.stop-1]
                and train.stop+1==cal.start and cal.stop+1==test.start,"Timeline")
        seller=model.Model(start,item["hashes"])
        def rows_in(sl):
            return (ix[:,0]>=sl.start)&(ix[:,0]<sl.stop)
        c,te=map(rows_in,(cal,test))
        scale=a.calibrate(seller.predict(x[c],"risk"),y[c,0])
        m.check(vars(scale)==item["scale"],"Calibration")
        pred=seller.evaluate(x[te],scale)
        np.testing.assert_allclose(scores[offset:offset+len(pred)],pred,rtol=0.,atol=1e-14)
        offset+=len(pred)
        alerts+=check_trades(archive,[row for row in rows if row["day"] in a.DAYS[test]],original,seller,scale)
    m.check(not original and offset==len(scores),"Lost cases")
    active=ix[:,0]>=u.START
    pnl=(scores[:,3]>0)*(y[active,2]-y[active,3])
    clock=concentration(ix[active,0]-u.START,pnl)
    ref.check.match(clock["mean_day"],fit["full"]["vs_hold"]["net"])
    for key in r.COHORTS:
        for sc in o.SCENARIOS:
            cohort=[row for row in rows if row["cohort"]==key and row["scenario"]==sc]
            summary=result["cohorts"][key][sc]
            ref.check.match(sum(float(row["now"] if row["sell"]=="True" else row["original"])
                                for row in cohort),summary["learned"])
            m.check(len(cohort)==summary["n"],"Wrong cohort size")
    report=dict(predictions=offset,orders=len(rows),alerts=alerts,concentration=clock,
        source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit124.py"))
    m.atomic(ROOT/"audit.json",json.dumps(report,indent=2,allow_nan=False))
    print(report)


if __name__=="__main__":
    m.lower_priority()
    run()
