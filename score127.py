"""Paired timing effects on common events. No optimization across arms."""
import json
import numpy as np
from performance95 import bootstrap
import seconds127 as z
from seconds127 import m,r,ROOT,ARMS,REQUIRED,PRIMARY,WINDOWS,check


def version():
    return dict(z.version(),**{k:m.digest(m.BASE/k) for k in ("score127.py","performance95.py")})


def decompose(values):
    original=values["grid_60_60"]
    immediate=values[PRIMARY]
    lag=values["grid_180_180"]
    buy_only=values["grid_180_60"]
    sale_only=values["grid_60_180"]
    delta=dict(trigger=immediate-values["grid_15_60"],buy=values["grid_15_60"]-original,
               early_sale=values["tick_15_15"]-immediate,earlier_total=immediate-original,
               late_buy=buy_only-original,late_sale=sale_only-original,
               late_interaction=lag-buy_only-sale_only+original,late_total=lag-original)
    np.testing.assert_allclose(delta["late_buy"]+delta["late_sale"]+delta["late_interaction"],
                               delta["late_total"],rtol=0.,atol=1e-8)
    np.testing.assert_allclose(delta["trigger"]+delta["buy"],delta["earlier_total"],rtol=0.,atol=1e-8)
    return {k:bootstrap(v,np.zeros_like(v))["vs_cash"] for k,v in delta.items()}


def same(stats,old):
    for k in stats:
        if isinstance(stats[k],float):
            check.match(stats[k],old[k])
        else:
            m.check(stats[k]==old[k],"Changed control "+k)


def evaluate(name,days,events,original,audit,daily):
    stats={}
    pnl={}
    passed=True
    for key in ARMS:
        first,values,_=r.account(days,events[key])
        skip=sorted(values,key=values.get,reverse=True)[:3]
        other,alt,_=r.account(days,events[key],skip)
        if key=="grid_60_60":
            prev=original["periods"][name]["scenarios"]["normal"]["methods"]["react"]
            same(first,prev["all"])
            same(other,prev["ex3"])
        if key=="grid_180_180":
            same(first,audit["comparison"][name]["fixed"])
            check.match(other["net"],audit["comparison"][name]["ex3"])
        if key in REQUIRED:
            passed=passed and all(rec["net"]>0 and rec["active"]>=30 and not (rec["halt"] or rec["residual"])
                                  for rec in (first,other))
        for tag,path in (("all",values),("ex3",alt)):
            daily.extend((name,key,tag,day,v) for day,v in path.items())
        pnl[key]=np.asarray(list(values.values()))
        stats[key]=dict(all=first,ex3=other,removed=skip)
    effects=decompose(pnl)
    cash=bootstrap(pnl[PRIMARY],np.zeros(len(days)))["vs_cash"]
    passed=passed and min(cash["low"],effects["trigger"]["low"],effects["earlier_total"]["low"])>0
    return dict(passed=bool(passed),arms=stats,effects=effects,vs_cash=cash)


def run():
    code=version()
    _,original,audit=z.evidence()
    ROOT.mkdir(exist_ok=True,parents=True)
    events,orders=z.replay()
    daily=[]
    results={name:evaluate(name,days,events,original,audit,daily) for name,days in WINDOWS.items()}
    for key,row in results["all"]["arms"].items():
        s=row["all"]
        print(key,s["filled"],s["stopped"],round(s["net"],2),round(row["ex3"]["net"],2),s["halt"])
    m.check(code==version(),"Changed evidence")
    m.save_csv(ROOT/"alternatives.csv","arm day asset at tick_us begin_us buy_first buy_last sale_us sell_first sell_last paid qty price trigger reason net left",orders)
    m.save_csv(ROOT/"daily.csv","window arm sample day net",daily)
    report=dict(code=code,periods=results,passed=all(k["passed"] for k in results.values()),
           files={k:m.digest(ROOT/k) for k in ("alternatives.csv","daily.csv")})
    m.atomic(ROOT/"result.json",json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
