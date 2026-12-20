"""Random acceptance conditional on the realized trade count, or on the dates and proposal counts."""
from pathlib import Path
import json
import numpy as np
from continuation75 import (OUT as BASE,load,eligible,Account,step,DATES,ASSETS,PLAN,
                            utc,read,check,compare,lower_priority,digest,atomic,save_csv,intervals)

OUT = Path("reports/random76")
SPEC = json.loads(Path("plan76.json").read_text())


def simulate(method,cache,events,mask):
    a = Account("USDC","normal")
    selected = np.flatnonzero(mask)
    if len(selected):
        boundaries = np.flatnonzero(np.diff(events[selected,0]))+1
        for batch in np.split(selected,boundaries):
            d = int(events[batch[0],0])
            slots = events[batch]
            scores = np.zeros((PLAN["last_sell_decision"],len(ASSETS)))
            scores[slots[:,1],slots[:,2]] = 1.
            step(a,int(DATES[d]),scores,cache,method)
    return a


def sample_day(rng,groups,n):
    mask = np.zeros(n,dtype=bool)
    for ix,k in groups:
        mask[rng.choice(ix,k,replace=False)] = True
    return mask


def vector(a):
    return np.array([a.days.get(int(d),0.) for d in DATES])


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    result = json.loads((BASE/"result.json").read_text())
    for f,h in result["files"].items():
        check(digest(BASE/f)==h,"Changed run")
    p,cache = load()
    forecasts = {(r["method"],r["decision"],r["asset"]):float(r["pred_advantage"])
                 for r in read("predictions.csv",BASE)}
    trials,stats,ledger,overlap = [],[],[],[]
    for j,method in enumerate(("market","up")):
        scores,_ = eligible(p,cache,method,"normal")
        events = np.argwhere(scores>0)
        mask = np.array([forecasts[method,utc(int(DATES[d])+int(i)*900000),ASSETS[a]]>0 for d,i,a in events])
        a = simulate(method,cache,events,mask)
        selected = vector(a)
        days = [r for r in read("days.csv",BASE) if (r["method"],r["policy"],r["scenario"])==(method,"advantage","normal")]
        np.testing.assert_array_equal(selected,[float(r["net"]) for r in days])
        earlier = {(r["decision"],r["asset"]):float(r["net"]) for r in read("trades.csv",BASE)
                   if (r["method"],r["policy"],r["scenario"])==(method,"base","normal")}
        after = {(r[2],r[5]):r[-1] for r in a.trades}
        for label,keys in (("shared",earlier.keys()&after.keys()),("skipped",earlier.keys()-after.keys()),
                           ("new",after.keys()-earlier.keys())):
            overlap.append([method,label,len(keys),sum(earlier.get(k,0.) for k in sorted(keys)),
                            sum(after.get(k,0.) for k in sorted(keys))])
        groups = []
        for d in np.unique(events[mask,0]):
            ix = np.flatnonzero(events[:,0]==d)
            groups.append((ix,int(mask[ix].sum())))
        for k,kind in enumerate(("same_day","same_count")):
            rng = np.random.default_rng(SPEC["seed"]+2*j+k)
            n = SPEC["draws"]
            balances = np.zeros((n,len(DATES)))
            attempts = accepted = 0
            counts = []
            while accepted<n:
                attempts += 1
                check(attempts<100000,"Too few comparable paths")
                if kind=="same_day":
                    random = sample_day(rng,groups,len(events))
                else:
                    random = rng.random(len(events))<(1/16 if method=="market" else 1/32)
                    if random.sum()<len(a.trades):
                        continue
                trial = simulate(method,cache,events,random)
                if kind=="same_count" and len(trial.trades)!=len(a.trades):
                    continue
                counts.append(len(trial.trades))
                balances[accepted] = vector(trial)
                trials.append([method,kind,accepted,attempts,int(random.sum()),len(trial.trades),
                              len(set(r[2][:10] for r in trial.trades)),balances[accepted].sum(),trial.dd,trial.halt])
                accepted += 1
            mean = balances.mean(0)
            net = balances.sum(1)
            diff = selected-mean
            _,ci,_ = intervals(np.column_stack((np.ones(len(DATES)),diff)))
            stats.append([method,kind,n,attempts,int(mask.sum()),len(a.trades),selected.sum(),np.mean(counts),
                          net.mean(),*np.quantile(net,[.025,.5,.975]),int((net>=selected.sum()-1e-10).sum()),
                          diff.sum(),*(ci[:,0]*len(DATES))])
            print(*stats[-1],flush=True)
            ledger.extend([method,kind,utc(int(day))[:10],chosen,control] for day,chosen,control in zip(DATES,selected,mean))
    save_csv(OUT/"trials.csv","method group id attempt approved trades days net drawdown halt",trials)
    save_csv(OUT/"summary.csv","method group draws attempts approved trades strategy_net mean_trades mean_net lo median hi matched_or_better delta delta_lo delta_hi",stats)
    save_csv(OUT/"days.csv","method group day strategy_net mean_net",ledger)
    save_csv(OUT/"overlap.csv","method group trades base advantage",overlap)
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,code=digest(Path(__file__)),parent=digest(BASE/"result.json"),
           files={f:digest(OUT/f) for f in ("summary.csv","days.csv","trials.csv","overlap.csv")}),indent=2))


if __name__=="__main__":
    main()
