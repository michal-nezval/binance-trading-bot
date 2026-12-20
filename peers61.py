"""Post-hoc control: change only the chosen asset at the exact same signal times."""
from collections import defaultdict
import json
import numpy as np
from minute61 import (OUT,PLAN,ASSETS,QUOTES,DATES,DAY,load,verify,read,stamp,execute,MinuteAccount,
                      save_csv,compare,check,atomic,lower_priority)
from attribution44 import intervals

N = 1000


def main():
    lower_priority()
    rng = np.random.default_rng(6100)
    meta = verify()
    events = defaultdict(list)
    for r in read("events.csv",OUT):
        if r["quote"]=="USDC":
            events[r["decision"][:7]].append(r)
    chosen = MinuteAccount("USDC","normal")
    peers = [MinuteAccount("USDC","normal") for _ in range(N)]
    rows = []
    for m,group in sorted(events.items()):
        data = []
        for q in QUOTES:
            with load(meta,q,m) as f:
                data.append(f["day"])
        for d in sorted({int(r["decision"][8:10])-1 for r in group}):
            now = stamp(m+"-01")+d*DAY
            cases = [r for r in group if int(r["decision"][8:10])-1==d]
            picks = [[] for _ in peers]
            orig = []
            for r in cases:
                a = ASSETS.index(r["asset"])
                i = int(r["decision"][11:13])*60+int(r["decision"][14:])
                if not i and not d:
                    month = int(m[5:])
                    last = f"{int(m[:4])-(month==1)}-{(month-2)%12+1:02d}"
                    prior = []
                    for q in QUOTES:
                        with load(meta,q,last) as f:
                            prior.append(f["day"][-1,-1])
                else:
                    prior = [p[d-(i==0),i-1] for p in data]
                active = (prior[0][:,1:3].sum(1)>0)&(prior[1][:,1:3].sum(1)>0)
                check(active[a] and active.sum()>=5,"Unavailable quote")
                others = np.flatnonzero(active&(np.arange(len(ASSETS))!=a))
                for alt,sampled in zip(picks,rng.choice(others,N)):
                    alt.append((i,int(sampled),1.))
                orig.append((i,a,1.))
                def net(asset):
                    trade = execute(data[0][d],asset,i,125.,"normal")
                    return trade[7] if trade else 0.
                rows.append([r["decision"],r["asset"],len(others),net(a),np.mean([net(j) for j in others])])
            chosen.day(now,orig,data[0][d])
            for account,alt in zip(peers,picks):
                account.day(now,alt,data[0][d])
    daily = np.array([chosen.days.get(t,0.) for t in DATES])
    ledger = [float(r["net"]) for r in read("days.csv",OUT) if r["quote"]=="USDC" and r["scenario"]=="normal"]
    np.testing.assert_allclose(daily,ledger,atol=1e-8,rtol=0.)
    runs = np.array([[a.days.get(t,0.) for t in DATES] for a in peers])
    net = runs.sum(1)
    diff = daily-runs.mean(0)
    _,bounds,_ = intervals(np.column_stack((np.ones(len(DATES)),diff)))
    result = dict(post_hoc=True,runs=N,halted=sum(bool(a.halt) for a in peers),chosen=daily.sum(),
        mean=net.mean(),median=float(np.median(net)),percentiles=np.percentile(net,[2.5,97.5]).tolist(),
        better=int((net>daily.sum()).sum()),delta=diff.sum(),paired_interval=(bounds[:,0]*len(DATES)).tolist())
    save_csv(OUT/"other_assets.csv","decision asset peers standalone_net peer_average",rows)
    save_csv(OUT/"alternative_accounts.csv","draw trades halt net",([j,len(a.trades),a.halt,net[j]] for j,a in enumerate(peers)))
    atomic(OUT/"alternatives.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    main()
