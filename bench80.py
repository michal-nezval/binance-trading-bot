"""Reproducible evaluations of USDC and transfer scores under the minute-risk exit."""
from pathlib import Path
import json
import numpy as np
from stop79 import (OUT as BASE,BASE as MODELS,PLAN,ARMS,DATES,ASSETS,TICKET,LAST,DAY,END,
    SUMMARY,TRADE,Account,months,load,verify,stamp,utc,digest,atomic,read,save_csv,intervals,
    lower_priority,check,compare,execute,baseline,rates,minute)

QUOTES = ("USDC","USDT")


def frozen():
    record = json.loads((BASE/"result.json").read_text())
    check(record["code"]==digest(Path("stop79.py")),"Stale execution")
    for f,h in record["files"].items():
        check(digest(BASE/f)==h,"Changed parent")
    meta = json.loads((MODELS/"result.json").read_text())
    out = {}
    for arm in ARMS:
        path = MODELS/arm/"scores.npz"
        check(digest(path)==meta["inputs"][arm],"Changed forecasts")
        with np.load(path,allow_pickle=False) as data:
            np.testing.assert_array_equal(data["t"],DATES)
            for q in QUOTES:
                out[arm,q] = data[q]
    return out


def panels(q):
    meta = verify()
    d = 0
    for m in months(PLAN["start"][:7],END):
        with load(meta,q,m) as f:
            data = f["day"]
        for i,day in enumerate(data):
            now = stamp(m+"-01")+DAY*i
            check(now==DATES[d],"Date misalignment")
            yield d,now,day
            d += 1
    check(d==len(DATES),"Incomplete calendar")


def run(scores,excluded=None,order=execute):
    accounts = {}
    for q in QUOTES:
        group = {}
        for (arm,quote),p in scores.items():
            if quote!=q:
                continue
            check(p.shape==(len(DATES),LAST,len(ASSETS)) and np.isfinite(p).all(),"Bad forecast panel")
            for s in PLAN["scenarios"]:
                k = arm,q,s
                group[k] = Account(q,s,() if excluded is None else excluded[k])
        for d,now,day in panels(q):
            for k,a in group.items():
                a.day(now,scores[k[:2]][d],day,order=order)
        accounts.update(group)
    return accounts


def evaluate(out,scores,control,primary,order=execute):
    out.mkdir(exist_ok=True,parents=True)
    accounts = run(scores,order=order)
    top = {k:sorted(a.days,key=a.days.get,reverse=True)[:3] for k,a in accounts.items()}
    reduced = run(scores,top,order)
    rows,trades,ledger,stats = [],[],[],[]
    ref = read("days.csv",BASE)
    for k,a in accounts.items():
        arm,q,s = k
        summary = a.summary(reduced[k])
        rows.append([arm,*summary])
        trades.extend([arm,*r] for r in a.trades)
        ledger.extend([*k,utc(day)[:10],v,reduced[k].days[day]] for day,v in a.days.items())
        old = [r for r in ref if (r["arm"],r["quote"],r["scenario"])==(control[arm],q,s)]
        np.testing.assert_array_equal([stamp(r["day"]) for r in old],DATES)
        net = np.array(list(a.days.values()))
        change = net-np.array([float(r["net"]) for r in old])
        _,bounds,n = intervals(np.column_stack([np.ones(len(net)),net,change]))
        for j,(label,v) in enumerate((("net",net),("difference",change))):
            stats.append([*k,label,v.sum(),v[DATES>=stamp("2026-01-01")].sum(),*(len(net)*bounds[:,j]),n])
        if q=="USDC" and s=="normal":
            print(arm,*summary,flush=True)
    save_csv(out/"simulation.csv","arm "+SUMMARY,rows)
    save_csv(out/"trades.csv","arm "+TRADE,trades)
    save_csv(out/"days.csv","arm quote scenario day net replay_ex3",ledger)
    save_csv(out/"intervals.csv","arm quote scenario metric total net_2026 lo hi draws",stats)
    checks = [r[-1] for r in rows if r[0]==primary]
    primary_stats = [r for r in stats if r[:3]==[primary,"USDC","normal"]]
    check(len(checks)==6 and len(primary_stats)==2,"Missing scenarios")
    return bool(all(checks) and all(min(row[4:7])>0 for row in primary_stats))


def evidence(out,spec,passed,code,extra=()):
    files = ("simulation.csv","trades.csv","days.csv","intervals.csv",*extra)
    paths = ["bench80.py","stop79.py","replay40.py","plan40.json",*code]
    result = dict(spec=spec,passed=passed,sources={f:digest(Path(f)) for f in paths},
                  files={f:digest(out/f) for f in files})
    atomic(out/"result.json",json.dumps(result,indent=2))
