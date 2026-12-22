"""Verify feature clocks, saved model outputs, scores and the serial portfolio path."""
from collections import defaultdict
import csv
import json
import numpy as np
import score151 as s
from score151 import m,u,ROOT,CLOCK,TEST,e,LOAD


def csv_rows(file):
    with (ROOT/file).open(newline="") as src:
        return list(csv.DictReader(src))


def forecasts(z):
    import lightgbm as lgb
    info=LOAD(ROOT/"fit.json")
    x=u.predictors()
    net,paid=u.labels()
    scale=u.risk(x)
    rebuilt=u.combine(paid/500,u.gross_target(net,paid,scale)*scale)
    np.testing.assert_allclose(net,rebuilt,atol=1e-8,rtol=0.)
    for sp in u.FOLDS:
        row=info["folds"][sp.start]
        m.check(row["fit_end"]==u.DAYS[sp.calibration.start-2] and
                row["cal_end"]==u.DAYS[sp.test.start-2] and row["last"]==u.DAYS[sp.test.stop-1],
                "Incorrect training or calibration cutoff")
        pred=z[sp.test.start-u.START:sp.test.stop-u.START]
        signals=x[sp.test].reshape(-1,len(u.NAMES))
        for name in ("direct","gross","fill","prob"):
            file=ROOT/sp.start/(name+".txt")
            m.check(m.digest(file)==row[name],"Changed booster")
            model=lgb.Booster(model_file=str(file))
            def evaluate(features):
                return model.predict(features,num_threads=4)
            values=evaluate(signals).reshape(pred.shape[:-1])
            if name=="prob":
                cal=evaluate(x[sp.calibration].reshape(-1,len(u.NAMES)))
                adjust=u.d.a.calibrate(cal,net[sp.calibration].ravel()>0)
                values=adjust.apply(values)
                np.testing.assert_allclose(pred[...,3],adjust.prior)
            if name=="direct":
                values*=500
            if name=="gross":
                values*=scale[sp.test]
            if name=="fill":
                values=np.clip(values,0.,1.)
            np.testing.assert_allclose(pred[...,u.FIELDS.index(name)],values,atol=1e-10,rtol=0.)
        np.testing.assert_allclose(pred[...,0],pred[...,4]*500*((1+pred[...,5])*u.SELL/u.BUY-1),atol=1e-10)
    return int(net.size)


def ledgers(z,res):
    records=defaultdict(list)
    for r in csv_rows("orders.csv"):
        records[r["cost"],r["arm"],r["kind"],r["day"]].append(r)
    daily={(r["cost"],r["arm"],r["kind"],r["day"]):float(r["net"]) for r in csv_rows("daily.csv")}
    files=s.tape.manifest()
    modes={(sc,arm,kind):dict(cash=10000.,peak=10000.,dd=0.,halt="",count=0,filled=0)
           for sc in s.COSTS for arm in s.ARMS for kind in ("full","ex3")}
    n=0
    for i,day in enumerate(TEST):
        cache={}
        for key,state in modes.items():
            sc,arm,kind=key
            stats=res["groups"][sc][arm][kind]
            orders=iter(records.pop((*key,day),[]))
            before=state["cash"]
            if not state["halt"] and day not in stats["omitted"]:
                col=u.FIELDS.index(arm)
                next_minute=0
                for j in np.flatnonzero((z[i,:,:,col]>0).any(1)):
                    t=int(CLOCK[j])
                    if t<next_minute:
                        continue
                    k=max(range(8),key=lambda q:z[i,j,q,col])
                    asset=m.ASSETS[k]
                    r=next(orders)
                    m.check((r["asset"],int(r["minute"]))==(asset,t),"Wrong choice")
                    cap=min(500.,state["cash"]/20)
                    for field,value in (("budget",cap),("score",z[i,j,k,col]),("prob",z[i,j,k,2]),("base",z[i,j,k,3])):
                        e.match(float(r[field]),value)
                    if k not in cache:
                        cache[k]=s.tape.read(day,asset,files)
                    market=cache[k]
                    tx=e.z.price(market,t,cap,e.RULES[sc])
                    s.audit.verify(market,cap,e.RULES[sc],"hour",(day,t,asset),{},None,tx)
                    m.check(r["filled"]==str(bool(tx)),"Incorrect fill flag")
                    e.match(float(r["net"]),tx.net if tx else 0.)
                    state["count"]+=1
                    n+=1
                    if tx is None:
                        continue
                    state["filled"]+=1
                    for v in tx.marks:
                        equity=state["cash"]+v
                        state["peak"]=max(equity,state["peak"])
                        state["dd"]=max(state["dd"],1-equity/state["peak"])
                    state["cash"]+=tx.net
                    next_minute=tx.last+1
                    if tx.left or state["dd"]>=.02:
                        state["halt"]=("inventory" if tx.left else "drawdown")+" "+day
                        break
            m.check(next(orders,None) is None,"Extra order")
            e.match(state["cash"]-before,daily[(*key,day)])
    m.check(not records and len(daily)==len(TEST)*len(modes),"Incomplete audit")
    for (sc,arm,kind),state in modes.items():
        stats=res["groups"][sc][arm][kind]
        if kind=="ex3":
            best=sorted(TEST,key=lambda day:daily[sc,arm,"full",day],reverse=True)[:3]
            m.check(best==stats["omitted"],"Wrong exclusions")
        e.match(stats["net"],state["cash"]-10000)
        e.match(stats["drawdown_pct"],state["dd"]*100)
        m.check((stats["halt"],stats["submitted"],stats["filled"])==
                (state["halt"],state["count"],state["filled"]),"Ledger disagreement")
    return n


def run():
    res=LOAD(ROOT/"result.json")
    m.check(res["code"]==s.version() and all(m.digest(ROOT/k)==v for k,v in res["files"].items()),"Run drift")
    z=s.read()
    rows=forecasts(z)
    print("verified model outputs",rows,flush=True)
    count=ledgers(z,res)
    info=dict(code=m.digest(m.BASE/"audit151.py"),source=m.digest(ROOT/"result.json"),
              labels=rows,predictions=int(z[...,0].size),orders=count)
    m.atomic(ROOT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    m.lower_priority()
    run()
