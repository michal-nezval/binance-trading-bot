"""Separate the proposed time from the chosen asset with independent account replays."""
from pathlib import Path
import json
import numpy as np
from analog82 import parent,BASE
from source81 import PRIOR
from bench80 import (ASSETS,PLAN,DATES,LAST,TICKET,Account,execute,read,save_csv,atomic,check,digest,
                     compare,utc,stamp,intervals,lower_priority,panels,SUMMARY,TRADE)

OUT = Path("reports/assets83")
SPEC = json.loads(Path("plan83.json").read_text())


def random_others(index,rng,count):
    draws = rng.integers(0,len(ASSETS)-1,size=(count,len(index)))
    return draws+(draws>=index)


def calendar(index,choices):
    d,i,a = index.T
    active,inv = np.unique(d,return_inverse=True)
    if len(choices)!=len(a) or len(set(zip(d,i)))!=len(a):
        raise ValueError("Invalid proposal calendar")
    p = np.zeros((len(active),LAST,len(ASSETS)))
    p[inv,i,choices] = 1.
    return active,p


def replay(market,active,scores,scenario,excluded=()):
    acc = Account("USDC",scenario,excluded)
    for d,p in zip(active,scores,strict=True):
        acc.day(int(DATES[d]),p,market[d],order=execute)
    return acc


def daily(account):
    return np.array([account.days.get(int(t),0.) for t in DATES])


def matched(arm,index,market,scenario,reference):
    actual = {r["decision"]:r for r in reference}
    for d,i,a in index:
        at = utc(int(DATES[d]+i*900000))
        order = actual.pop(at,None)
        for sample in ("proposals","entries"):
            if sample=="entries" and order is None:
                continue
            budget = TICKET if sample=="proposals" else float(order["budget"])
            values = []
            for other in range(len(ASSETS)):
                trade = execute(market[d],other,int(i),budget,scenario)
                values.append(0. if trade is None else trade[7])
            if sample=="entries":
                check(order["asset"]==ASSETS[a],"Different market")
                compare(values[a],order["net"])
            mean = np.delete(values,a).mean()
            yield [arm,scenario,sample,at,ASSETS[a],budget,values[a],mean,values[a]-mean,*values]
    check(not actual,"Missing orders")


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    check(SPEC["parent"]==digest(BASE/"result.json"),"Changed parent")
    signals = parent()
    active = np.logical_or.reduce([p.max((1,2))>0 for p in signals.values()])
    market = {d:day.copy() for d,_,day in panels("USDC") if active[d]}
    ref = read("trades.csv",PRIOR)
    summary,orders,draws,tests,paired,ledger = [],[],[],[],[],[]
    recent = DATES>=stamp("2026-01-01")
    for arm,p in signals.items():
        idx = np.argwhere(p>0)
        days,control = calendar(idx,idx[:,2])
        null = random_others(idx[:,2],np.random.default_rng(SPEC["seed"]),SPEC["draws"])
        trials = [calendar(idx,choices)[1] for choices in null]
        for scenario in PLAN["scenarios"]:
            previous = [r for r in ref if (r["quote"],r["scenario"],r["arm"])==("USDC",scenario,arm)]
            paired.extend(matched(arm,idx,market,scenario,previous))
            for a,name in enumerate(["original",*ASSETS]):
                values = control if a==0 else calendar(idx,np.full(len(idx),a-1))[1]
                acc = replay(market,days,values,scenario)
                net = daily(acc)
                top = DATES[np.argsort(-net,kind="stable")[:3]]
                reduced = replay(market,days,values,scenario,top)
                summary.append([arm,name,*acc.summary(reduced)])
                orders.extend([arm,name,*r] for r in acc.trades)
                if a==0:
                    old = net
                    passed = bool(summary[-1][-1])
                    check([r[2] for r in acc.trades]==[r["decision"] for r in previous],"Signals differ")
                    np.testing.assert_array_equal([r[-1] for r in acc.trades],[float(r["net"]) for r in previous])
            paths = np.zeros((len(trials),len(DATES)))
            for j,values in enumerate(trials):
                acc = replay(market,days,values,scenario)
                paths[j] = daily(acc)
                draws.append([arm,scenario,j,len(acc.trades),paths[j].sum(),paths[j,recent].sum(),acc.dd*100,acc.halt])
            mean = paths.mean(0)
            delta = old-mean
            profit = paths.sum(1)
            beaten = int((profit<old.sum()).sum())
            _,ci,n = intervals(np.column_stack((np.ones(len(DATES)),delta)))
            lo,hi = ci[:,0]*len(DATES)
            ok = passed and lo>0 and delta[recent].sum()>0 and beaten>=.95*len(profit)
            tests.append([arm,scenario,old.sum(),mean.sum(),np.median(profit),beaten,delta.sum(),
                          delta[recent].sum(),lo,hi,n,int(ok)])
            ledger.extend([arm,scenario,utc(int(d))[:10],u,v] for d,u,v in zip(DATES,old,mean))
            print(*tests[-1],flush=True)
        del trials
    save_csv(OUT/"simulation.csv","arm choice "+SUMMARY,summary)
    save_csv(OUT/"trades.csv","arm choice "+TRADE.replace("forecast_bp","selected"),orders)
    save_csv(OUT/"matched.csv","arm scenario sample decision asset budget net mean_others delta "+" ".join(ASSETS),paired)
    save_csv(OUT/"random.csv","arm scenario trial trades net net_2026 dd_pct halt",draws)
    save_csv(OUT/"comparison.csv","arm scenario net mean median beaten delta delta_2026 lo hi blocks passed",tests)
    save_csv(OUT/"days.csv","arm scenario day net mean",ledger)
    files = ("simulation.csv","trades.csv","matched.csv","random.csv","comparison.csv","days.csv")
    code = ("assets83.py","plan83.json","bench80.py","stop79.py","replay40.py","attribution44.py")
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,passed=all(r[-1] for r in tests if r[0]==SPEC["primary"]),
           sources={f:digest(Path(f)) for f in code},files={f:digest(OUT/f) for f in files}),indent=2))


if __name__=="__main__":
    main()
