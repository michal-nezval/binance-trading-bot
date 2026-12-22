"""Cross the regime screen with three portfolio policies and benchmark frozen controls."""
import json
import allocate159 as a
from allocate159 import m,e,ROOT,LOAD,PRIMARY,WINDOWS,ARMS


def version():
    return dict(a.version(),script159=m.digest(m.BASE/"score159.py"))


def evidence():
    refs=[]
    for mod,folder in ((a.old,a.data.ROOT),(a.prev,a.prev.ROOT)):
        src=folder/"result.json"
        info=LOAD(src)
        m.check(info["code"]==mod.version() and LOAD(folder/"audit.json")["source"]==m.digest(src),"Stale control")
        refs.append(info["groups"])
    return refs


def failures(groups,bounds):
    errors=[k for k,v in bounds.items() if v["low"]<=0]
    for w,costs in groups.items():
        for sc,res in costs.items():
            first=res[PRIMARY]["standard"]
            same=res["regime_one"]["standard"]
            if first["net"]<=max(same["net"],res["regime_four"]["standard"]["net"]) or first["drawdown_pct"]>same["drawdown_pct"]:
                errors.append("/".join((w,sc,"comparison")))
            if w=="combined" and first["active_days"]<30:
                errors.append(sc+"/sample")
            for tag,v in res[PRIMARY].items():
                if v["halt"] or v["residual"] or v["net"]<=0:
                    errors.append("/".join((w,sc,tag)))
    return errors


def run():
    code=version()
    controls,filtered=evidence()
    decisions=a.prev.s.read()
    events=a.prepare(LOAD(a.data.s.OUT/"selection.json"),decisions)
    raw,fetch,total=a.data.read()
    m.check(LOAD(a.data.s.OUT/"selection.json")==raw,"Selection changed")
    daily=[]
    orders=[]
    groups={}
    pnl={}
    checked=matched=0
    for w,days in WINDOWS.items():
        costs=groups[w]={}
        for sc in e.RULES:
            res=costs[sc]={}
            for arm in ARMS:
                results=res[arm]={}
                paths=a.runs(days,events,fetch,arm,sc)
                for tag,acc in paths.items():
                    stats=results[tag]=e.z.describe(acc)
                    if arm in ("all_one","all_four"):
                        baseline=controls[w][sc]["arms"][arm[4:]+"_learned"][tag]
                        a.old.compare(stats,{k:v for k,v in baseline.items() if k!="per_1000"})
                        matched+=1
                    elif arm=="regime_one" and tag!="without_oct10":
                        a.old.compare(stats,filtered[w][sc]["2000"]["regime"][tag])
                        matched+=1
                    checked+=len(acc.ledger)
                    key=w,sc,arm,tag
                    daily.extend((*key,d,v) for d,v in acc.daily.items())
                    fills={(d,k):tx for d,_,k,_,tx in acc.ledger}
                    for d,t,k,_,_,_,cap,filled,net in acc.orders:
                        tx=fills.get((d,k))
                        orders.append((*key,d,t,k,events[d]["rank"].index(k)+1,cap,int(filled),
                                       tx.paid if tx else 0.,net,tx.reason if tx else "miss"))
                if w=="combined" and sc=="normal":
                    pnl[arm]=list(paths["standard"].daily.values())
            print(w,sc,{k:round(v["standard"]["net"],2) for k,v in res.items()},flush=True)
    m.check(matched==88 and version()==code,"Incorrect control count or sources")
    bounds={}
    for k in ("regime_one","regime_four"):
        pair=e.r.perf.bootstrap(pnl[PRIMARY],pnl[k])
        bounds[k]=pair["vs_price"]
        bounds["cash"]=pair["vs_cash"]
    errors=failures(groups,bounds)
    ROOT.mkdir(exist_ok=True,parents=True)
    m.atomic(ROOT/"events.json",json.dumps(events,indent=2))
    header="window cost arm tag day "
    m.save_csv(ROOT/"daily.csv",header+"net",daily)
    m.save_csv(ROOT/"orders.csv",header+"minute asset rank cap filled paid net reason",orders)
    files={k:m.digest(ROOT/k) for k in ("events.json","daily.csv","orders.csv")}
    result=dict(code=code,groups=groups,bounds=bounds,errors=errors,checked=checked,matched=matched,prints=total,files=files)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(bounds,errors)


if __name__=="__main__":
    m.lower_priority()
    run()
