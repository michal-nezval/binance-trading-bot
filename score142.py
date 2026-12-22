"""Paired liquidity and profitability, simultaneous baskets vs one coin."""
import json
import numpy as np
import markets142 as data
import portfolio142 as b
from markets142 import e,m,ROOT,LOAD,WINDOWS

PRIMARY="four_learned"


def version():
    return dict(data.version(),**{k:m.digest(m.BASE/k) for k in ("score142.py","portfolio142.py")})


def compare(actual,reference):
    for k,v in reference.items():
        if k=="early":
            continue
        if isinstance(v,float):
            e.match(actual[k],v)
        else:
            m.check(actual[k]==v,"Reference mismatch "+k)


def issues(groups):
    errors=[]
    for win,scenarios in groups.items():
        for sc,res in scenarios.items():
            arms=res["arms"]
            standard=arms[PRIMARY]["standard"]
            control=arms["one_learned"]["standard"]
            if standard["net"]<=control["net"] or standard["drawdown_pct"]>control["drawdown_pct"]:
                errors.append("/".join((win,sc,"comparison")))
            if win=="combined" and standard["active_days"]<30:
                errors.append(sc+"/too_few")
            for tag,v in arms[PRIMARY].items():
                if v["net"]<=0 or v["halt"] or v["residual"]:
                    errors.append("/".join((win,sc,tag)))
    errors.extend(k for k,v in groups["combined"]["normal"]["bounds"].items() if v["low"]<=0)
    return errors


def matched(days,events,fetch,sc):
    # Fixed-ticket diagnostics only. No credit for capital not actually used.
    rows=[]
    for d in days:
        if d not in events:
            continue
        g=events[d]
        choices=[(asset,500) for asset in g["rank"][:4]]+[(g["rank"][0],2000)]
        vals=[]
        for asset,budget in choices:
            tx=fetch(d,asset,budget,sc,"learned")
            vals.extend([tx.paid if tx else 0.,tx.net if tx else 0.])
        rows.append(vals)
    arr=np.array(rows)
    totals=arr.sum(0).reshape(5,2)
    extra=arr[:,[3,5,7]].sum(1)
    larger=arr[:,9]-arr[:,1]
    return dict(rows=len(rows),totals=totals.tolist(),additional_ranks=float(extra.sum()),
                extra_first=float(larger.sum()),better=int((extra>larger+1e-8).sum()),
                worse=int((extra<larger-1e-8).sum()))


def run():
    code=version()
    events,fetch,prints=data.read()
    old=LOAD(data.s.OUT/"result.json")["groups"]
    baseline=LOAD(e.ROOT/"result.json")["groups"]
    daily=[]
    orders=[]
    groups={}
    checked=verified=0
    for win,days in WINDOWS.items():
        scenarios=groups[win]={}
        for sc in e.RULES:
            arms={}
            pnl={}
            for arm,(n,policy,size) in b.ARMS.items():
                results=arms[arm]={}
                runs=b.runs(days,events,fetch,arm,sc)
                for tag,acc in runs.items():
                    stats=results[tag]=e.z.describe(acc)
                    stats["per_1000"]=1000*stats["net"]/stats["paid"] if stats["paid"] else None
                    if n==1:
                        compare(stats,baseline[win][sc]["arms"][policy]["2000"][tag])
                        verified+=1
                    if arm=="small" and sc in e.o.SCENARIOS:
                        compare(stats,old[win][sc]["arms"]["four"][tag])
                        verified+=1
                    checked+=len(acc.ledger)
                    daily.extend((win,sc,arm,tag,d,net) for d,net in acc.daily.items())
                    txs={(d,k):tx for d,t,k,cap,tx in acc.ledger}
                    for d,t,k,_,_,_,cap,filled,net in acc.orders:
                        tx=txs.get((d,k))
                        orders.append((win,sc,arm,tag,d,t,k,events[d]["rank"].index(k)+1,cap,int(filled),
                              tx.paid if tx else 0.,net,tx.reason if tx else "",tx.trigger if tx else -1,
                              tx.last if tx else -1))
                pnl[arm]=np.array(list(runs["standard"].daily.values()))
            bounds={}
            for label in ("one_learned","four_hour","four_ten"):
                pair=e.r.perf.bootstrap(pnl[PRIMARY],pnl[label])
                bounds["vs_cash"]=pair["vs_cash"]
                bounds["vs_"+label]=pair["vs_price"]
            scenarios[sc]=dict(arms=arms,bounds=bounds,matched=matched(days,events,fetch,sc))
            print(win,sc,{k:round(v["standard"]["net"],2) for k,v in arms.items()},flush=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    m.save_csv(ROOT/"daily.csv","window scenario arm tag day net",daily)
    m.save_csv(ROOT/"orders.csv","window scenario arm tag day minute asset rank cap filled paid net reason trigger last",orders)
    m.check(version()==code and verified==120,"Invalid sources or baseline count")
    failed=issues(groups)
    result=dict(code=code,groups=groups,filled=checked,verified=verified,prints=prints,
                orders=fetch.cache_info().currsize,failed=failed,passed=not failed,
                files={k:m.digest(ROOT/k) for k in ("orders.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(checked,verified,failed)


if __name__=="__main__":
    m.lower_priority()
    run()
