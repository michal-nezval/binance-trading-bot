"""Paired calendar accounting and concentration tests for resting bids."""
import json
from performance95 import bootstrap
import rest126 as r
from rest126 import m,ROOT,SCENARIOS,METHODS,WINDOWS,account


def version():
    return dict(r.src.version(),**{k:m.digest(m.BASE/k) for k in ("rest126.py","score126.py",
        "reports/through126/events.json","check108.py","performance95.py")})


def trade_rows(alltx):
    for (sc,method),events in alltx.items():
        for day,trades in sorted(events.items()):
            for k,at,tx in trades:
                if tx is None:
                    yield sc,method,day,k,at,*([None]*13)
                else:
                    yield (sc,method,day,k,at,tx.price,tx.start,tx.paid,tx.qty,tx.trigger,tx.reason,
                           tx.sale,tx.last,tx.left,tx.gross,tx.fee,tx.slip,tx.net)


def evaluate(days,alltx,window,daily):
    scenarios={}
    passed=True
    for sc in SCENARIOS:
        methods={}
        pnl={}
        for method in METHODS:
            events=alltx[sc,method]
            stats,net,_=account(days,events)
            skip=sorted(net,key=net.get,reverse=True)[:3]
            alt,ex,_=account(days,events,skip)
            methods[method]=dict(all=stats,ex3=alt,omitted=skip)
            pnl[method]=list(net.values())
            for tag,path in (("all",net),("ex3",ex)):
                daily.extend((window,sc,method,tag,day,v) for day,v in path.items())
            if method=="limit":
                passed=passed and all(s["active"]>=30 and s["net"]>0 and not (s["halt"] or s["residual"])
                                      for s in (stats,alt))
        bounds=bootstrap(pnl["limit"],pnl["react"])
        bounds["vs_reactive"]=bounds.pop("vs_price")
        if sc=="normal":
            passed=passed and all(v["low"]>0 for v in bounds.values())
        scenarios[sc]=dict(methods=methods,bounds=bounds)
        t=methods["limit"]
        print(window,sc,t["all"]["active"],t["all"]["filled"],round(t["all"]["net"],2),
              round(t["ex3"]["net"],2),round(sum(pnl["react"]),2),t["all"]["halt"],flush=True)
    return dict(scenarios=scenarios,passed=bool(passed))


def run():
    code=version()
    alltx=r.outcomes()
    daily=[]
    results={name:evaluate(days,alltx,name,daily) for name,days in WINDOWS.items()}
    m.save_csv(ROOT/"alternatives.csv","scenario method day asset at price first paid qty trigger reason sale last left gross fee slip net",
               list(trade_rows(alltx)))
    m.save_csv(ROOT/"daily.csv","window scenario method sample day net",daily)
    m.check(version()==code,"Mixed evidence")
    out=dict(code=code,periods=results,passed=all(g["passed"] for g in results.values()),
             files={k:m.digest(ROOT/k) for k in ("alternatives.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
