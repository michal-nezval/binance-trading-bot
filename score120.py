"""Paired length and feature-set tests using frozen forecasting and fill code."""
import json
import numpy as np
import length120 as t
from length120 import a,m,d,u,h,s,ref,g,LONG,SHORT,RICH,WINDOWS,ROOT

RULES=("calibrated","consensus")


def read():
    info=a.ready94.load(ROOT/"fit.json")
    path=ROOT/"scores.npz"
    m.check(info["code"]==t.version() and info["sha"]==m.digest(path),"Wrong fit")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==a.DAYS and tuple(z["common"])==t.CALENDAR and
                tuple(z["assets"])==m.ASSETS and tuple(z["fields"])==t.FIELDS,"Clock mismatch")
        scores={LONG:z[LONG],SHORT:z[SHORT]}
    old,prior,truth=ref.inputs()
    scores[RICH]=np.stack([old[k] for k in t.FIELDS],axis=-1)
    x,y=h.read()
    np.testing.assert_array_equal(y[t.OFFSET+u.START:],truth)
    base=a.ready94.load(g.ROOT/"result.json")
    m.check(base["code"]==m.digest(m.BASE/"score119.py") and
            all(m.digest(g.ROOT/k)==v for k,v in base["files"].items()),"Reference mismatch")
    history=(y[...,0]>u.BARRIER)
    ref_rates=np.empty_like(history[t.OFFSET:],float)
    for arm,_,cal,test in t.folds():
        if arm==LONG:
            ref_rates[test.start-t.OFFSET:test.stop-t.OFFSET]=history[cal].mean((0,1))
    np.testing.assert_array_equal(ref_rates[u.START:],prior)
    return scores,ref_rates,y[t.OFFSET:],u.w.labels(),base["periods"]


def period_inputs(scores,part):
    result={LONG:scores[LONG][part]}
    if part.start>=u.START:
        for key in (SHORT,RICH):
            result[key]=scores[key][part.start-u.START:part.stop-u.START]
    m.check(all(x.shape==result[LONG].shape for x in result.values()),"Bad period")
    return result


def continuous(scores,net):
    """Follow probability ordering even when a fixed threshold has no support."""
    k=scores.argmax(-1)
    chosen=np.take_along_axis(net,k[...,None],axis=-1)[...,0]
    other=(net.sum(2)-chosen)/(net.shape[2]-1)
    return chosen.mean(1),other.mean(1)


def paired_mean(x,y):
    return s.sim.perf.bootstrap(x/len(x),y/len(y))["vs_price"]


def metrics(data,y,net):
    price=y[...,0]>u.BARRIER
    printed=y[...,2].astype(bool)
    result={}
    error={}
    daily={}
    for arm,x in data.items():
        raw,p,agree=np.moveaxis(x,-1,0)
        m.check((agree<=p).all() and np.isfinite(x).all(),"Bad consensus")
        error[arm]={k:((x[...,i]-price)**2).mean((1,2)) for i,k in enumerate(t.FIELDS[:2])}
        best,peers=continuous(p,net)
        daily[arm]=best
        clear=g.breadth(p)
        result[arm]=dict(brier={k:float(v.mean()) for k,v in error[arm].items()},
                         printed_brier=float(((p-price)**2)[printed].mean()),printed=int(printed.sum()),
                         observations=p.size,leader_net=float(best.mean()),peer_net=float(peers.mean()),
                         advantage=paired_mean(best,peers),coverage={k:g.support(x[...,i]) for i,k in enumerate(t.FIELDS)},
                         stable_days=int(g.breadth(agree).any(1).sum()),signals=int(clear.sum()))
    pairs={}
    for first,second in ((LONG,SHORT),(RICH,SHORT),(LONG,RICH)):
        if second in data:
            pairs[first+"_vs_"+second]=dict(brier_improvement={
                k:paired_mean(error[second][k],error[first][k]) for k in error[first]},
                leader_improvement=paired_mean(daily[first],daily[second]))
    return dict(models=result,paired=pairs)


def evaluate(name,sl,inputs,files,orders,daily):
    scores,prior,truth,net,base=inputs
    days=a.DAYS[sl]
    data=period_inputs(scores,sl)
    stats=metrics(data,truth[sl],net[sl])
    outcomes={}
    passed=True
    for rule in RULES:
        accounts={}
        arms={}
        for arm,panel in data.items():
            p=panel[...,t.FIELDS.index(rule)]
            replay=ref.replay(days,p,prior[sl],files)
            report={}
            for sc,(acc,alt) in replay.items():
                row=dict(all=acc.summary(),ex3=alt.summary(),omitted=alt.excluded)
                if arm==RICH:
                    original=base[name]["arms"][rule]["scenarios"][sc]
                    m.check(row["all"]==original["all"] and row["ex3"]==original["ex3"],"Baseline changed")
                for tag,account in (("all",acc),("ex3",alt)):
                    if rule=="consensus" and arm==LONG:
                        v=row[tag]
                        passed=passed and v["active_days"]>=30 and v["net"]>0 and not (v["halt"] or v["residual"])
                    orders.extend((name,rule,arm,sc,tag,*tx) for tx in account.orders)
                    daily.extend((name,rule,arm,sc,tag,day,v) for day,v in account.daily.items())
                report[sc]=row
            accounts[arm]=list(replay["normal"][0].daily.values())
            arms[arm]=report
        bounds={"vs_cash":s.sim.perf.bootstrap(accounts[LONG],np.zeros(len(days)))["vs_cash"]}
        for k in (SHORT,RICH):
            if k in data:
                bounds["vs_"+k]=s.sim.perf.bootstrap(accounts[LONG],accounts[k])["vs_price"]
        if rule=="consensus":
            passed=passed and all(v["low"]>0 for v in bounds.values())
        outcomes[rule]=dict(arms=arms,bounds=bounds)
    return dict(passed=bool(passed),metrics=stats,accounts=outcomes)


def run():
    data=read()
    files=s.sim.tape.manifest()
    orders=[]
    daily=[]
    results={}
    for name,sl in WINDOWS.items():
        results[name]=evaluate(name,sl,data,files,orders,daily)
        print(name,{k:{arm:round(v["normal"]["all"]["net"],2) for arm,v in row["arms"].items()}
                    for k,row in results[name]["accounts"].items()},flush=True)
    m.save_csv(ROOT/"orders.csv","period rule model scenario sample day minute asset score rank_score prior cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","period rule model scenario sample day net",daily)
    report=dict(passed=all(v["passed"] for v in results.values()),periods=results,
                files={f:m.digest(ROOT/f) for f in ("orders.csv","daily.csv","fit.json")},
                code=m.digest(m.BASE/"score120.py"))
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
