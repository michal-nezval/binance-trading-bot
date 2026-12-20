"""Verify earlier and later fills and separately mark any unresolved inventory."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import numpy as np
from earlier63 import (OUT,QUOTES,ASSETS,PLAN,COST,read,save_csv,atomic,digest,check,compare,lower_priority)
from audit62 import reconcile,minute,circle,tether
from audit61 import reference


def key(r):
    return tuple(r[k] for k in ("period","method","quote","scenario"))


def month(job):
    m,rows = job
    data = np.stack([np.stack([reader(a,m) for a in ASSETS],axis=1) for reader in (circle,tether)])
    prior = None
    results,flags = [],[]
    for r,before,target in rows:
        when = r["decision"]
        start = (int(when[8:10])-1)*1440
        i = start+minute(when)
        if i==0:
            if prior is None:
                num = int(m[5:])
                prev = f"{int(m[:4])-(num==1)}-{(num-2)%12+1:02d}"
                prior = np.array([[reader(a,prev)[-1] for a in ASSETS] for reader in (circle,tether)])
            obs = prior
        else:
            obs = data[:,i-1]
        h = QUOTES.index(r["quote"])
        a = ASSETS.index(target)
        price = reference(obs,a,h,True)
        check(price is not None,"Inactive signal")
        gap = 10000*np.log(price/obs[h,a,3])
        compare(gap-COST,r["excess_gap_bp"])
        for b in range(len(ASSETS)):
            other = reference(obs,b,h,True)
            if other is not None:
                check(10000*np.log(other/obs[h,b,3])<=gap+1e-8,"Better asset available")
        check(r["asset"]==("BTC" if r["method"]=="btc" else target),"Entry mismatch")
        day = data[h,start:start+1440,ASSETS.index(r["asset"])]
        values = reconcile(day,r,before)
        results.append((key(r),values))
        left = float(r["residual"])
        if left>0:
            delay,share,_ = PLAN["scenarios"][r["scenario"]]
            close = float(day[-1,3])
            sell = day[:,5]-day[:,7]
            t = minute(when)
            end = PLAN["last_sell_decision"]*15
            start_sale = end+delay
            px = day[t+delay,5]/day[t+delay,4]
            close_series = day[:,3]
            for j in range(t+15,end+1,15):
                if close_series[j-1]<=px*(1-PLAN["stop"]) or (j>=t+45 and
                        close_series[j-1]<close_series[j-16]<close_series[j-31]):
                    start_sale = j+delay
                    break
            compare(share*sell[start_sale:].sum(),r["proceeds_before_costs"])
            flags.append([*key(r),when,r["asset"],float(r["qty"]),left,close,left*close,
                          float(r["net"]),float(r["net"])+left*close,sell[start_sale:].sum(),
                          share*sell[start_sale:].sum(),share*sell[max(0,t-30):t].sum()])
    return results,flags


def audit(folder=OUT):
    lower_priority()
    result = json.loads((folder/"result.json").read_text())
    check(result["events"]==digest(folder/"events.csv") and result["trades"]==digest(folder/"trades.csv"),
          "Changed replays")
    events = {(r["quote"],r["decision"]):r["asset"] for r in read("events.csv",folder)}
    by_month,cash,prev = defaultdict(list),{},{}
    for r in read("trades.csv",folder):
        when = r["decision"]
        k = key(r)
        check(prev.get(k,"")<when,"Overlapping positions")
        prev[k] = r["last_attempt"]
        before = cash.get(k,PLAN["initial_cash"])
        cash[k] = before+float(r["net"])
        by_month[when[:7]].append((r,before,events[r["quote"],when]))
    totals,flags = defaultdict(list),[]
    with ProcessPoolExecutor(4,initializer=lower_priority) as pool:
        for batch,partial in pool.map(month,by_month.items()):
            flags.extend(partial)
            for k,values in batch:
                totals[k].append(values)
    summary = []
    for r in read("simulation.csv",folder):
        k = key(r)
        compare(len(totals[k]),r["trades"])
        compare(cash.get(k,PLAN["initial_cash"])-PLAN["initial_cash"],r["net"])
        total = np.sum(totals[k],axis=0) if totals[k] else np.zeros(4)
        compare(total[-1],r["net"])
        summary.append([*k,len(totals[k]),*total])
    prefix = "period method quote scenario "
    save_csv(folder/"costs.csv",prefix+"trades gross fees slippage net",summary)
    save_csv(folder/"unfinished.csv",prefix+"decision asset qty left close mark trade_net marked_net exit_sell_volume exit_capacity prior30_capacity",flags)
    report = dict(confirmed=sum(map(len,totals.values())),scenarios=len(summary),unresolved=len(flags),
                  source=digest(Path(__file__)))
    atomic(folder/"audit.json",json.dumps(report,indent=2))
    print(report)


if __name__=="__main__":
    audit()
