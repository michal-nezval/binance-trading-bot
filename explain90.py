"""Reconcile size-dependent net forecasts vs standalone fills and the original portfolio."""
from pathlib import Path
from collections import defaultdict
import json
import numpy as np
from replay89 import signals,OUT as SOURCE,ASSETS,PLAN,DATES,panels,execute,utc,check,digest,atomic,lower_priority,compare,save_csv
from opportunity88 import outcomes
from verify40 import read
from audit79 import minute

OUT = Path("reports/explain90")
SPEC = json.loads(Path("plan90.json").read_text())


def split(small,large):
    if not small or not large or not 0<small[3]<=large[3]:
        raise ValueError("A filled purchase at both sizes is required")
    compare(small[3]/small[4],large[3]/large[4])
    check(small[1]<=large[1] and small[2]==large[2],"Unexpected exit ordering")
    exposure = (large[3]-small[3])*small[7]/small[3]
    liquidation = large[7]-large[3]*small[7]/small[3]
    compare(large[7]-small[7],exposure+liquidation)
    return exposure,liquidation


def category(ticket,v):
    if ticket==125:
        check(v[0]>0 and v[0]>=v[1],"Bad small choice")
        return "small"
    check(ticket==1000 and v[1]>max(v[0],0.),"Bad large choice")
    return "both" if v[0]>0 else "large_only"


def flips(x,y):
    return [int(np.sum((x<=0)&(y>0))),int(np.sum((x>0)&(y<=0)))]


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    audit = json.loads((SOURCE/"audit.json").read_text())
    check(digest(SOURCE/"result.json")==SPEC["source"]==audit["result"],"Stale account")
    check(audit["detail"]==digest(SOURCE/"costs_by_trade.csv"),"Changed costs")
    for f,h in json.loads((SOURCE/"result.json").read_text())["files"].items():
        check(digest(SOURCE/f)==h,"Changed evidence")
    _,old = signals()
    net,_,_ = outcomes()
    with np.load(SOURCE/"predictions.npz",allow_pickle=False) as data:
        values = data["flow"]
    costs = {(r["scenario"],r["decision"]):r for r in read("costs_by_trade.csv",SOURCE)
             if (r["mode"],r["arm"])==("stress","flow")}
    orders = defaultdict(list)
    for r in read("trades.csv",SOURCE):
        if (r["mode"],r["arm"])==("stress","flow"):
            orders[r["decision"][:10]].append(r)
    groups = defaultdict(list)
    rows,summary,counts = [],[],[]
    for d,day,market in panels("USDC"):
        for r in orders.pop(utc(day)[:10],[]):
            s,t,a = r["scenario"],r["decision"],ASSETS.index(r["asset"])
            i = minute(t)//15
            c = costs.pop((s,t))
            check(c["asset"]==r["asset"],"Wrong cost match")
            v = values[d,i,a]
            group = category(int(r["ticket"]),v)
            compare(v.max(),r["forecast_usdc"])
            actual = execute(market,a,i,float(r["budget"]),s)
            compare(actual[7],r["net"])
            small,large = (execute(market,a,i,b,s) for b in (125.,1000.))
            k = list(PLAN["scenarios"]).index(s)
            compare(small[7],net[d,i,a,0,k])
            compare(large[7],net[d,i,a,1,k])
            exposure,liquidation = split(small,large)
            observed = [*v,small[3],large[3],small[7],large[7],exposure,liquidation,
                        float(c["gross"]),float(c["fees"]),float(c["slippage"]),float(r["net"])]
            tag = "prior" if old[d] else "outside"
            rows.append([s,t,ASSETS[a],group,tag,*observed])
            for label in (group,"all"):
                for period in (tag,"all"):
                    groups[s,label,period].append(observed)
    check(not orders and not costs,"Missing matches")
    for key,batch in groups.items():
        data = np.array(batch)
        summary.append([*key,len(data),*flips(data[:,4],data[:,5]),int((data[:,4]>0).sum()),
                        int((data[:,5]>0).sum()),int((data[:,-1]>0).sum()),*data.sum(0)])
    for k,s in enumerate(PLAN["scenarios"]):
        x,y = net[...,0,k],net[...,1,k]
        counts.append([s,x.size,*flips(x,y),int((x>0).sum()),int((y>0).sum())])
    fields = "forecast125 forecast1000 paid125 paid1000 net125 net1000 exposure liquidation gross fees slippage ledger"
    save_csv(OUT/"matches.csv","scenario decision asset group period "+fields,rows)
    save_csv(OUT/"totals.csv","scenario group period count improved_sign worse_sign wins125 wins1000 ledger_wins "+fields,summary)
    save_csv(OUT/"grid.csv","scenario count improved_sign worse_sign wins125 wins1000",counts)
    files = ("grid.csv","totals.csv","matches.csv")
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,confirmed=len(rows),code=digest(Path(__file__)),
           files={f:digest(OUT/f) for f in files}),indent=2))
    print(len(rows),counts)


if __name__=="__main__":
    main()
