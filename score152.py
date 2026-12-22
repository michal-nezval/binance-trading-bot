"""Forward portfolio test, opportunity cost on prior account, and matched-peer diagnostics."""
import csv
import json
import numpy as np
import guard152 as g
from guard152 import ROOT,TEST,CLOCK,m,e,u,s,LOAD,ARMS


def version():
    return dict(g.version(),**{k:m.digest(m.BASE/k) for k in ("score152.py","reports/guard152/guard.json")})


def read(folder,name):
    with (folder/name).open(newline="") as src:
        return list(csv.DictReader(src))


def adjusted():
    info=LOAD(ROOT/"guard.json")
    m.check(info["code"]==g.version() and info["sha"]==m.digest(ROOT/"calibration.csv"),"Changed guard")
    z=s.read()
    new=z.copy()
    for sp in u.FOLDS:
        block=slice(sp.test.start-u.START,sp.test.stop-u.START)
        for col,arm in enumerate(ARMS):
            fee=info["guards"][sp.start][arm]["penalty"]
            new[block,...,col]=g.apply(z[block,...,col],fee)
    return z,new


def summary(values):
    v=np.asarray(values,dtype=float)
    return dict(n=len(v),winners=int((v>0).sum()),losses=int((v<0).sum()),
                gains=float(v[v>0].sum()),cost=float(-v[v<0].sum()),net=float(v.sum()))


def peers(score,new,net,paid):
    i,j,k=g.maxima(score)
    chosen=net[i,j,k]
    spent=paid[i,j,k]
    other=(net[i,j].sum(1)-chosen)/7
    budgets=paid[i,j].sum(1)-spent
    # Match the capital in the chosen coin and the mean of the other seven.
    common=np.minimum(spent,budgets/7)
    keep=new[i,j,k]>0
    active=common>0
    own=np.divide(chosen,spent,out=np.zeros_like(spent),where=active)
    rest=np.divide(other*7,budgets,out=np.zeros_like(spent),where=active)
    def contrast(mask):
        a,b,c=i[mask],chosen[mask],other[mask]
        count=np.bincount(a,minlength=len(net))
        def aggregate(x):
            return np.bincount(a,weights=x,minlength=len(net))/np.maximum(1,count)
        bounds=e.r.perf.bootstrap(aggregate(b),aggregate(c))["vs_price"]
        w=common*mask
        units=w.sum()
        return dict(n=len(a),days=int((count>0).sum()),selected=float(b.mean()) if len(a) else None,
                    peer=float(c.mean()) if len(a) else None,matched=int((w>0).sum()),
                    selected_bp=float(1e4*w@own/units) if units else None,
                    peer_bp=float(1e4*w@rest/units) if units else None,interval=bounds)
    return dict(all=contrast(np.ones_like(keep)),surviving=contrast(keep),
                rejected=summary(chosen[~keep]),misses=int(((spent==0)&~keep).sum()))


def baseline(arm,ledger,filtered,new):
    old={(r["day"],int(r["minute"]),r["asset"]):float(r["net"]) for r in ledger
         if (r["cost"],r["arm"],r["kind"])==("normal",arm,"full")}
    revised={order[:3]:order[-1] for order in filtered.orders}
    refused={k for k in old if new[TEST.index(k[0]),(k[1]-20)//5,m.ASSETS.index(k[2])]<=0}
    skipped=set(old)-revised.keys()
    shared=old.keys()&revised.keys()
    added=revised.keys()-old.keys()
    m.check(refused<=skipped,"Rejected order still present")
    change=sum(revised[k]-old[k] for k in shared)
    result=dict(refused=summary([old[k] for k in sorted(refused)]),
                other_absent=summary([old[k] for k in sorted(skipped-refused)]),
                added=summary([revised[k] for k in sorted(added)]),shared=len(shared),shared_change=change)
    e.match(sum(revised.values())-sum(old.values()),result["added"]["net"]+change-
            result["refused"]["net"]-result["other_absent"]["net"])
    return result


def issues(groups,bounds):
    errors=[]
    if groups["normal"]["factored"]["full"]["active_days"]<30:
        errors.append("sample")
    for sc,item in groups.items():
        for key,row in item["factored"].items():
            if row["net"]<=0 or row["halt"] or row["residual"]:
                errors.append(sc+"/"+key)
    for name,pair in bounds.items():
        if pair["low"]<=0:
            errors.append(name)
    return errors


def run():
    code=version()
    g.evidence()
    original,new=adjusted()
    net,paid=(v[u.START:] for v in u.labels())
    diagnostics={arm:peers(original[...,i],new[...,i],net,paid) for i,arm in enumerate(ARMS)}
    files=s.tape.manifest()
    full=s.replay(new,files)
    skip={k:tuple(sorted(acc.daily,key=acc.daily.get,reverse=True)[:3]) for k,acc in full.items()}
    alt=s.replay(new,files,skip)
    groups={}
    orders=[]
    daily=[]
    for sc in s.COSTS:
        groups[sc]={}
        for arm in ARMS:
            records=groups[sc][arm]={}
            for kind,ledger in (("full",full),("ex3",alt)):
                acc=ledger[arm,sc]
                records[kind]=s.describe(acc)
                orders.extend((sc,arm,kind,*row) for row in acc.orders)
                daily.extend((sc,arm,kind,*row) for row in acc.daily.items())
                print(sc,arm,kind,len(acc.ledger),round(acc.cash-10000,2),acc.halt,flush=True)
    old=read(s.ROOT,"orders.csv")
    base=read(s.ROOT,"daily.csv")
    for i,arm in enumerate(ARMS):
        diagnostics[arm]["account"]=baseline(arm,old,full[arm,"normal"],new[...,i])
    previous={r["day"]:float(r["net"]) for r in base if
              (r["cost"],r["arm"],r["kind"])==("normal","factored","full")}
    bounds=e.r.perf.bootstrap(list(full["factored","normal"].daily.values()),[previous[d] for d in TEST])
    bounds["vs_original"]=bounds.pop("vs_price")
    m.check(code==version() and files==s.tape.manifest(),"Sources changed")
    m.save_csv(ROOT/"orders.csv","cost arm kind day minute asset score prob base budget filled net",orders)
    m.save_csv(ROOT/"daily.csv","cost arm kind day net",daily)
    errors=issues(groups,bounds)
    result=dict(code=code,groups=groups,diagnostic=diagnostics,bounds=bounds,
        files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")},errors=errors,passed=not errors)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(bounds,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
