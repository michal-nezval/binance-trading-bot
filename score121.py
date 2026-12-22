"""Evaluate complementary feature sets with paired, whole-day comparisons."""
import json
import numpy as np
import sources121 as f
from sources121 import ROOT,SCHEMA,NEW,SHORT,RICH,a,m,d,g,s,t,u,base,ref

M,T,B,F="minute62","trades83","depth86",RICH
FACTORS=("trades","book")


def effects(values):
    ordinary,trades,book,full=[np.asarray(values[k],float) for k in (M,T,B,F)]
    result=dict(trades_no_book=trades-ordinary,trades_with_book=full-book,
                book_no_trades=book-ordinary,book_with_trades=full-trades,
                interaction=full-book-trades+ordinary,
                extra_minutes=ordinary-values[SHORT],book_on_classic=values["book56"]-values[SHORT])
    result["trades"]=(result["trades_no_book"]+result["trades_with_book"])/2
    result["book"]=(result["book_no_trades"]+result["book_with_trades"])/2
    np.testing.assert_allclose(result["book"]+result["trades"],full-ordinary,rtol=0.,atol=1e-10)
    return result


def compare(values,average=False):
    result={}
    for key,delta in effects(values).items():
        result[key]=s.sim.perf.bootstrap(delta/len(delta) if average else delta,np.zeros_like(delta))["vs_cash"]
    return result


def inputs():
    fit=a.ready94.load(ROOT/"fit.json")
    path=ROOT/"scores.npz"
    m.check(fit["code"]==f.version() and fit["sha"]==m.digest(path) and
            {k:tuple(v) for k,v in fit["schema"].items()}==SCHEMA,"Changed study")
    original,prior,y,net,_=base.read()
    data={k:original[k] for k in (SHORT,RICH)}
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==t.CALENDAR and tuple(z["assets"])==m.ASSETS
                and tuple(z["fields"])==t.FIELDS,"Wrong axis")
        for arm in NEW:
            data[arm]=z[arm]
    reference=a.ready94.load(t.ROOT/"result.json")
    m.check(reference["code"]==m.digest(m.BASE/"score120.py") and
            all(m.digest(t.ROOT/k)==v for k,v in reference["files"].items()),"Wrong reference")
    obs=np.isfinite(d.predictors()[u.START:,:t.K,:,d.LOCAL.index(f.BOOK[0])])
    return data,prior[u.START:],y[u.START:],net[u.START:],reference["periods"],obs


def diagnostics(data,price,net,available):
    stats={}
    skill={}
    rank={}
    for arm,panel in data.items():
        raw,p,agree=np.moveaxis(panel,-1,0)
        err=(p-price)**2
        skill[arm]=-err.mean((1,2))
        rank[arm],peers=base.continuous(p,net)
        stats[arm]=dict(raw=float(np.mean((raw-price)**2)),brier=float(err.mean()),
             brier_available=float(err[available].mean()) if available.any() else None,
             brier_missing=float(err[~available].mean()) if not available.all() else None,
             net_at_leader=float(rank[arm].mean()),net_at_others=float(peers.mean()),
             selected=g.support(p),consensus=g.support(agree))
    return dict(models=stats,observations=price.size,book_present=int(available.sum()),
                brier_gain=compare(skill,True),leader_gain=compare(rank,True))


def evaluate(name,sl,source,files,orders,daily):
    data,prior,y,net,reference,obs=source
    x={k:v[sl] for k,v in data.items()}
    days=t.CALENDAR[sl]
    diag=diagnostics(x,y[sl,...,0]>u.BARRIER,net[sl],obs[sl])
    outcomes={}
    for rule in base.RULES:
        arms={}
        pnl={}
        for arm in SCHEMA:
            forecast=x[arm][...,t.FIELDS.index(rule)]
            accounts=ref.replay(days,forecast,prior[sl],files)
            report={}
            for sc,(acc,alt) in accounts.items():
                row=dict(all=acc.summary(),ex3=alt.summary(),omitted=alt.excluded)
                if arm in (SHORT,RICH):
                    orig=reference[name]["accounts"][rule]["arms"][arm][sc]
                    m.check(row["all"]==orig["all"] and row["ex3"]==orig["ex3"],"Changed reference account")
                for tag,account in (("all",acc),("ex3",alt)):
                    for tx in account.orders:
                        day,minute,asset=tx[:3]
                        idx=(sl.start+days.index(day),minute//5,m.ASSETS.index(asset))
                        orders.append((name,rule,arm,sc,tag,*tx,int(obs[idx])))
                    daily.extend((name,rule,arm,sc,tag,day,v) for day,v in account.daily.items())
                report[sc]=row
            pnl[arm]=np.array(list(accounts["normal"][0].daily.values()))
            arms[arm]=report
        outcomes[rule]=dict(arms=arms,contribution=compare(pnl))
        print(name,rule,[(k,round(v.sum(),2)) for k,v in pnl.items()],flush=True)
    return dict(metrics=diag,accounts=outcomes)


def run():
    data=inputs()
    files=s.sim.tape.manifest()
    orders=[]
    daily=[]
    results={name:evaluate(name,sl,data,files,orders,daily) for name,sl in s.PERIODS.items()}
    contributions={factor:all(period["metrics"]["brier_gain"][factor]["low"]>0 and
                 all(rule["contribution"][factor]["low"]>0 for rule in period["accounts"].values())
                 for period in results.values()) for factor in FACTORS}
    viable={arm:all(row["net"]>0 and row["active_days"]>=30 and not (row["halt"] or row["residual"])
                 for period in results.values() for rule in period["accounts"].values()
                 for sc in rule["arms"][arm].values() for row in (sc["all"],sc["ex3"])) for arm in SCHEMA}
    m.save_csv(ROOT/"orders.csv","period rule model scenario sample day minute asset score rank_score prior cap filled net book_present",orders)
    m.save_csv(ROOT/"daily.csv","period rule model scenario sample day net",daily)
    report=dict(contributions=contributions,viable=viable,periods=results,
                files={k:m.digest(ROOT/k) for k in ("fit.json","orders.csv","daily.csv")},
                code=m.digest(m.BASE/"score121.py"))
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
