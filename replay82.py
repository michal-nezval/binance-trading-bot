"""Replay accepted analogs and count-matched random subsets on the exact same tape."""
import json
from pathlib import Path
import numpy as np
from analog82 import (SPEC,OUT,BASE,parent,folds,lower_priority,DATES,utc,save_csv,check,atomic,digest)
from prints81 import (PLAN,SUMMARY,TRADE,Account,simulate,build,execute,read,stamp,intervals)


def load():
    meta = json.loads((OUT/"training.json").read_text())
    check(meta["spec"]==SPEC,"Plan changed")
    for path,h in meta["sources"].items():
        check(digest(Path(path))==h,"Stale code")
    for f,h in meta["files"].items():
        check(digest(OUT/f)==h,"Stale training")
    with np.load(OUT/"mask.npz",allow_pickle=False) as data:
        np.testing.assert_array_equal(data["t"],DATES)
        return data["keep"]


def groups(p,mask):
    proposed = np.argwhere(p>0)
    for _,start,stop in folds():
        times = DATES[proposed[:,0]]
        idx = proposed[(times>=start)&(times<stop)]
        if len(idx):
            yield idx,int(mask[tuple(idx.T)].sum())


def placebo(p,mask,cache,rng):
    blocks = list(groups(p,mask))
    for _ in range(SPEC["draws"]):
        test = {}
        for idx,n in blocks:
            for d,i,a in idx[rng.choice(len(idx),size=n,replace=False)]:
                if d not in test:
                    test[d] = np.zeros_like(p[d])
                test[d][i,a] = p[d,i,a]
        acc = Account("USDC","normal")
        def place(day,asset,i,budget,scenario,mark):
            result = execute(cache[day,asset],i,budget,scenario)
            return None if result is None else result[0]
        for d in sorted(test):
            day = int(DATES[d])
            acc.day(day,test[d],day,order=place)
        yield len(acc.trades),acc.cash-PLAN["initial_cash"],acc.halt


def main():
    lower_priority()
    mask,p = load(),parent()
    cache = build(p)
    parent()
    ref = read("days.csv",BASE)
    rows,trades,ledger,stats,null = [],[],[],[],[]
    results = {}
    for arm,raw in p.items():
        scores = np.where(mask,raw,0.)
        passed = True
        for s in PLAN["scenarios"]:
            previous = [r for r in ref if (r["arm"],r["scenario"])==(arm,s)]
            np.testing.assert_array_equal([stamp(r["day"]) for r in previous],DATES)
            before = np.array([float(r["net"]) for r in previous])
            np.testing.assert_array_equal(list(simulate(raw,cache,s).days.values()),before)
            acc = simulate(scores,cache,s)
            reduced = simulate(scores,cache,s,sorted(acc.days,key=acc.days.get,reverse=True)[:3])
            rows.append([arm,*acc.summary(reduced)])
            passed &= bool(rows[-1][-1])
            print(*rows[-1],flush=True)
            trades.extend([arm,*r,*detail] for r,detail in zip(acc.trades,acc.details,strict=True))
            ledger.extend([arm,s,utc(d)[:10],v,reduced.days[d]] for d,v in acc.days.items())
            net = np.array(list(acc.days.values()))
            delta = net-before
            _,ci,n = intervals(np.column_stack((np.ones(len(net)),net,delta)))
            for j,(label,v) in enumerate((("net",net),("difference",delta))):
                stats.append([arm,s,label,v.sum(),v[DATES>=stamp("2026-01-01")].sum(),*(len(net)*ci[:,j]),n])
                if s=="normal":
                    passed &= bool(min(stats[-1][3:6])>0)
            if s=="normal":
                actual = acc.cash-PLAN["initial_cash"]
        draws = list(placebo(raw,mask,cache,np.random.default_rng(SPEC["seed"])))
        null.extend([arm,j,*r] for j,r in enumerate(draws))
        profits = np.array([r[1] for r in draws])
        beaten = int((profits<actual).sum())
        results[arm] = dict(proposed=int((raw>0).sum()),accepted=int((scores>0).sum()),
                            actual=actual,random_median=float(np.median(profits)),beaten=beaten,
                            passed=passed and beaten>=0.95*len(draws))
        print(arm,results[arm],flush=True)
    save_csv(OUT/"simulation.csv","arm "+SUMMARY,rows)
    save_csv(OUT/"trades.csv","arm "+TRADE+" entry_px buy_first_us buy_last_us sale_minute sell_first_us sell_last_us",trades)
    save_csv(OUT/"days.csv","arm scenario day net replay_ex3",ledger)
    save_csv(OUT/"intervals.csv","arm scenario metric total net_2026 lo hi draws",stats)
    save_csv(OUT/"random.csv","arm sample trades net halt",null)
    files = ("simulation.csv","trades.csv","days.csv","intervals.csv","random.csv","training.json")
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,results=results,passed=results[SPEC["primary"]]["passed"],
           code=digest(Path(__file__)),files={f:digest(OUT/f) for f in files}),indent=2))


if __name__=="__main__":
    main()
