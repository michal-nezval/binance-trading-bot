"""Calendar placebos for a sparse schedule, never used to enter trades."""
from collections import defaultdict
import json
import numpy as np
from minute61 import OUT,ASSETS,QUOTES,DATES,DAY,load,verify,months,END,read,stamp,MinuteAccount,save_csv,atomic,lower_priority
from attribution44 import intervals


def main():
    lower_priority()
    events = defaultdict(list)
    for r in read("events.csv",OUT):
        if r["quote"]=="USDC":
            t = r["decision"]
            events[stamp(t[:10])].append((int(t[11:13])*60+int(t[14:]),ASSETS.index(r["asset"]),1.))
    meta = verify()
    controls = [MinuteAccount("USDC","normal") for _ in range(29)]
    previous = None
    for m in months("2024-12",END):
        panels = []
        for q in QUOTES:
            with load(meta,q,m) as f:
                panels.append(f["day"])
        for i,day in enumerate(panels[0]):
            now = stamp(m+"-01")+i*DAY
            for offset,acc in enumerate(controls):
                group = events.get(now+offset*DAY,())
                if not group:
                    continue
                orders = []
                for j,a,edge in group:
                    prior = [p[i,j-1] for p in panels] if j else previous
                    active = (prior[0][:,1:3].sum(1)>0)&(prior[1][:,1:3].sum(1)>0)
                    if active[a] and active.sum()>=5:
                        orders.append((j,a,edge))
                acc.day(now,orders,day)
            previous = [p[i,-1].copy() for p in panels]
    daily = np.array([[acc.days.get(t-offset*DAY,0.) for t in DATES] for offset,acc in enumerate(controls)])
    net = daily.sum(1)
    ledger = [float(r["net"]) for r in read("days.csv",OUT) if r["quote"]=="USDC" and r["scenario"]=="normal"]
    np.testing.assert_allclose(daily[0],ledger,atol=1e-8,rtol=0.)
    delta = daily[0]-daily[1:].mean(0)
    _,bounds,_ = intervals(np.column_stack((np.ones(len(delta)),daily[0],delta)))
    result = dict(post_hoc=True,mean=net[1:].mean(),better=int((net[1:]>net[0]).sum()),
        halted=sum(bool(a.halt) for a in controls[1:]),chosen=net[0],delta=delta.sum(),
        net_interval=(bounds[:,0]*len(delta)).tolist(),paired_interval=(bounds[:,1]*len(delta)).tolist())
    save_csv(OUT/"calendar.csv","days_earlier trades halt net",([j,len(a.trades),a.halt,net[j]] for j,a in enumerate(controls)))
    atomic(OUT/"calendar.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    main()
