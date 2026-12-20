"""Random acceptance control for model 72, preserving timing, costs and occupied slots."""
from pathlib import Path
import json
import numpy as np
from confirm72 import (OUT as PREVIOUS,stamp,DATES,original,main as confirm,barrier,purchase,
                       Account,compare,check,utc,lower_priority,digest,read,save_csv,intervals,atomic)

OUT = Path("reports/chance73")
SPEC = json.loads(Path("plan73.json").read_text())


def replay(p,cache,active,accept):
    a = Account("USDC","normal")
    for j,d in enumerate(active):
        day = int(DATES[d])
        def place(_,asset,i,budget,s,mark):
            info = cache[day,asset]
            side,_ = barrier(info[0],info[1],15*i,1)
            if side=="none" or not accept(j,i,side):
                return None
            return purchase(info,i,budget,s)[2]
        a.day(day,p[d],None,order=place)
    return a


def daily(a):
    return np.array([a.days.get(int(d),0.) for d in DATES])


def describe(a):
    net = daily(a)
    return [len(a.trades),len(set(r[2][:10] for r in a.trades)),net.sum(),net[DATES>=stamp("2026-01-01")].sum(),100*a.dd,a.halt]


def matched(up):
    original_rows = {(r["decision"],r["asset"]):r for r in read("fixed.csv",PREVIOUS)}
    original = set(original_rows)
    actual = {(r[2],r[5]):r for r in up.trades}
    fixed = {k for k,r in original_rows.items() if r["side"]=="up" and r["filled"]=="1"}
    rows = []
    for label,group in (("shared",fixed&actual.keys()),("displaced",fixed-actual.keys()),
                        ("new",actual.keys()-original),("rejected",original-fixed)):
        rows.append([label,len(group),sum(float(original_rows[k]["original"]) for k in group if k in original),
                    sum(float(original_rows[k]["up"]) for k in group if k in original),
                    sum(actual[k][-1] for k in group if k in actual)])
    compare(sum(r[-1] for r in rows),daily(up).sum())
    save_csv(OUT/"overlap.csv","group proposals immediate fixed_up actual_up",rows)
    print(rows,flush=True)


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    cache = confirm()
    record = json.loads((PREVIOUS/"result.json").read_text())
    check(record["code"]==digest(Path("confirm72.py")),"Stale model")
    for f,h in record["files"].items():
        check(digest(PREVIOUS/f)==h,"Changed results")
    p = original()
    active = np.flatnonzero((p>0).any((1,2)))
    controls = {}
    old = read("days.csv",PREVIOUS)
    for side in ("up","down","both"):
        a = replay(p,cache,active,lambda j,i,direction:side=="both" or direction==side)
        if side!="both":
            expected = [float(r["net"]) for r in old if r["method"]==side and r["scenario"]=="normal"]
            np.testing.assert_array_equal(daily(a),expected)
        controls[side] = a
    up = daily(controls["up"])
    matched(controls["up"])
    rng = np.random.default_rng(SPEC["seed"])
    draws = np.zeros((SPEC["replicates"],len(DATES)))
    rows = [[s,*describe(a)] for s,a in controls.items()]
    for n in range(len(draws)):
        coins = rng.random((len(active),p.shape[1]))<.5
        account = replay(p,cache,active,lambda j,i,direction:coins[j,i])
        draws[n] = daily(account)
        rows.append([n,*describe(account)])
        if (n+1)%200==0:
            print(n+1,flush=True)
    save_csv(OUT/"simulation.csv","id trades days net net_2026 dd_pct halt",rows)
    mean = draws.mean(0)
    down,both = daily(controls["down"]),daily(controls["both"])
    save_csv(OUT/"days.csv","day up down both random_mean",
             [[utc(int(d))[:10],*v] for d,*v in zip(DATES,up,down,both,mean)])
    nets = draws.sum(1)
    _,bounds,n = intervals(np.column_stack((np.ones(len(DATES)),up-mean,up-down,up-both)))
    info = dict(spec=SPEC,up=float(up.sum()),down=float(down.sum()),both=float(both.sum()),
                mean=float(nets.mean()),quantiles=np.quantile(nets,[.025,.5,.975]).tolist(),
                matched_or_better=int((nets>=up.sum()).sum()),halted=sum(bool(row[-1]) for row in rows[3:]),
                mean_trades=float(np.mean([r[1] for r in rows[3:]])),draws=n,
                differences={label:dict(net=float((up-v).sum()),interval=(len(DATES)*bounds[:,j]).tolist())
                             for j,(label,v) in enumerate((("random",mean),("down",down),("both",both)))},
                source=digest(PREVIOUS/"result.json"),code=digest(Path(__file__)))
    atomic(OUT/"result.json",json.dumps(info,indent=2))
    print(info["mean"],info["matched_or_better"],info["differences"])


if __name__=="__main__":
    main()
