"""Evaluate the longer candle model against identical clocks and feature controls."""
import json
import numpy as np
import long122 as l
import archives122 as src
from long122 import a,m,d,g,t,q,s,u,h,ROOT,HISTORY,BOUNDARY,LONG
from score120 import ref,continuous,paired_mean,RULES


def early(sl,p,truth):
    hit=g.breadth(p[sl])
    i=np.flatnonzero(hit.any(1))
    j=hit[i].argmax(1)
    k=p[sl][i,j].argmax(1)
    price=truth[sl,...,0][i,j,k]
    return dict(days=len(i),slots=int(hit.sum()),dates=[HISTORY[sl][day] for day in i],
                cleared=int((price>u.BARRIER).sum()),first_mean_bp=float(price.mean()*10000) if len(i) else None)


def read():
    scores=src.inputs()
    short,_,truth,_,previous32,_=q.inputs()
    rich,prior,y,net,_=q.base.read()
    np.testing.assert_array_equal(y[u.START:],truth)
    stored=a.ready94.load(q.ROOT/"result.json")
    m.check(stored["code"]==m.digest(m.BASE/"score121.py") and
            all(m.digest(q.ROOT/k)==v for k,v in stored["files"].items()),"Wrong 121 reference")
    previous=stored["periods"]
    return {LONG:scores[BOUNDARY:],t.LONG:rich[t.LONG],q.M:short[q.M],q.RICH:short[q.RICH]},prior,y,net,previous32,previous


def dayscores(name,sl,all_scores):
    data={LONG:all_scores[LONG][sl],t.LONG:all_scores[t.LONG][sl]}
    if name in s.PERIODS:
        for k in (q.M,q.RICH):
            data[k]=all_scores[k][sl.start-u.START:sl.stop-u.START]
    m.check(all(x.shape==data[LONG].shape for x in data.values()),"Wrong common days")
    return data


def metrics(data,y,net):
    win=y[...,0]>u.BARRIER
    stats={}
    err={}
    leader={}
    for key,x in data.items():
        p=x[...,1]
        err[key]=((win-p)**2).mean((1,2))
        leader[key],other=continuous(p,net)
        stats[key]=dict(brier=float(err[key].mean()),selection=float(leader[key].mean()),
                        peers=float(other.mean()),coverage=g.support(p),robust=g.support(x[...,2]))
    pairs={k:dict(brier_gain=paired_mean(err[k],err[LONG]),leader_gain=paired_mean(leader[LONG],leader[k]))
           for k in data if k!=LONG}
    return dict(models=stats,vs=pairs)


def run():
    full=src.inputs()
    _,targets=h.read()
    old={}
    for train,cal,test in l.folds():
        if test.start>=t.OFFSET:
            continue
        sl=slice(test.start-l.START,test.stop-l.START)
        old[l.DAYS[test.start]]={k:early(sl,full[...,t.FIELDS.index(k)],targets[l.START:]) for k in RULES}
    source,prior,y,net,previous32,previous=read()
    files=s.sim.tape.manifest()
    orders=[]
    daily=[]
    results={}
    for name,sl in {**t.WINDOWS,"continuous":slice(0,len(a.DAYS))}.items():
        data=dayscores(name,sl,source)
        stats=metrics(data,y[sl],net[sl])
        accounts={}
        passed=True
        for rule in RULES:
            pnl={}
            arms={}
            for arm,x in data.items():
                group=ref.replay(a.DAYS[sl],x[...,t.FIELDS.index(rule)],prior[sl],files)
                report={}
                for sc,(main,alt) in group.items():
                    row=dict(all=main.summary(),ex3=alt.summary(),omitted=alt.excluded)
                    if arm!=LONG and name!="continuous":
                        control=(previous32 if arm==t.LONG else previous)[name]["accounts"][rule]["arms"][arm][sc]
                        m.check(row["all"]==control["all"] and row["ex3"]==control["ex3"],"Changed control")
                    for tag,account in (("all",main),("ex3",alt)):
                        if rule=="consensus" and arm==LONG:
                            v=row[tag]
                            passed=passed and v["active_days"]>=30 and v["net"]>0 and not (v["halt"] or v["residual"])
                        orders.extend((name,rule,arm,sc,tag,*tx) for tx in account.orders)
                        daily.extend((name,rule,arm,sc,tag,day,v) for day,v in account.daily.items())
                    report[sc]=row
                pnl[arm]=list(group["normal"][0].daily.values())
                arms[arm]=report
            bounds={"vs_cash":s.sim.perf.bootstrap(pnl[LONG],np.zeros(len(pnl[LONG])))["vs_cash"]}
            for k in pnl:
                if k!=LONG:
                    bounds["vs_"+k]=s.sim.perf.bootstrap(pnl[LONG],pnl[k])["vs_price"]
            if rule=="consensus":
                passed=passed and all(v["low"]>0 for k,v in bounds.items() if k!="vs_"+q.RICH)
            accounts[rule]=dict(arms=arms,bounds=bounds)
            print(name,rule,[(k,round(sum(v),2)) for k,v in pnl.items()],flush=True)
        results[name]=dict(metrics=stats,accounts=accounts,passed=bool(passed))
    m.save_csv(ROOT/"orders.csv","period rule model scenario sample day minute asset score rank_score prior cap filled net",orders)
    m.save_csv(ROOT/"daily.csv","period rule model scenario sample day net",daily)
    report=dict(passed=all(v["passed"] for v in results.values()),periods=results,older_price=old,
                files={k:m.digest(ROOT/k) for k in ("fit.json","orders.csv","daily.csv")},
                code=m.digest(m.BASE/"score122.py"))
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
