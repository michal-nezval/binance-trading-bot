"""Verify trade economics and the minute stop directly on historical spot ZIPs."""
from pathlib import Path
from collections import defaultdict
import json
import numpy as np
from stop79 import (OUT,BASE,PLAN,ASSETS,ARMS,LAST,DAY,DATES,TICKET,read,digest,atomic,lower_priority,
                    check,compare,minute,stamp,save_csv)
from intraday40 import circle,tether


def verify(r,raw):
    offset = (int(r["decision"][8:10])-1)*1440
    data = raw[offset:offset+1440]
    delay,share,slip = PLAN["scenarios"][r["scenario"]]
    fee = PLAN["fee"]
    start = minute(r["decision"])
    first = start+delay
    price = data[first,5]/data[first,4]
    spend = min(data[first,7]*share,float(r["budget"])/(1+fee)/(1+slip))
    quantity = spend/price
    compare(first,minute(r["entry"]))
    compare(quantity,r["qty"])
    compare(spend*(1+fee)*(1+slip),r["cost"])
    close = data[:,3]
    stops = np.flatnonzero(close[first:LAST*15]<=price*(1-PLAN["stop"]))+first+1
    grid = np.arange(start+15,LAST*15+1,15)
    falling = np.diff(close[grid-1])<0
    decline = grid[2:][falling[:-1]&falling[1:]]
    trigger,_,reason = min([(LAST*15,2,"close")]+[(k,0,"risk") for k in stops[:1]]+
                           [(k,1,"decline") for k in decline[:1]])
    check(reason==r["reason"],"Wrong exit")
    sale = int(trigger)+delay
    book = data[sale:]
    px = np.divide(book[:,5],book[:,4],out=book[:,0].copy(),where=book[:,4]>0)
    sold = np.minimum(quantity,np.cumsum((book[:,5]-book[:,7])*share/px))
    last = int(np.searchsorted(sold,quantity*(1-1e-12)))
    check(last<len(sold),"Incomplete sell")
    compare(sale+last,minute(r["last_attempt"]))
    proceeds = np.diff(np.r_[0.,sold[:last+1]])@px[:last+1]
    compare(r["proceeds_before_costs"],proceeds)
    fees = fee*(spend*(1+slip)+proceeds*(1-slip))
    friction = slip*(spend+proceeds)
    net = proceeds-spend-fees-friction
    compare(r["net"],net)
    return proceeds-spend,fees,friction,net


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    check(digest(Path("stop79.py"))==result["code"],"Changed model")
    for f,h in result["files"].items():
        check(digest(OUT/f)==h,"Changed evidence")
    scores = {}
    for arm in ARMS:
        with np.load(BASE/arm/"scores.npz",allow_pickle=False) as data:
            for q in ("USDC","USDT"):
                scores[arm,q] = data[q]
    groups,costs = defaultdict(list),defaultdict(list)
    previous,cash = defaultdict(str),defaultdict(lambda:PLAN["initial_cash"])
    def key(r):
        return r["arm"],r["quote"],r["scenario"]
    for r in read("trades.csv",OUT):
        k = key(r)
        when = r["decision"]
        check(previous[k]<when<r["entry"]<=r["last_attempt"] and r["last_attempt"][:10]==when[:10],"Overlap")
        previous[k] = r["last_attempt"]
        compare(min(TICKET,cash[k]*PLAN["limit"]),r["budget"])
        cash[k] += float(r["net"])
        d = (stamp(when[:10])-DATES[0])//DAY
        x = scores[k[:2]][d,minute(when)//15]
        check(x.max()>0 and ASSETS[x.argmax()]==r["asset"],"Wrong selection")
        compare(x.max(),r["forecast_bp"])
        groups[k[1],when[:7],r["asset"]].append(r)
    for (q,m,a),batch in groups.items():
        raw = (circle if q=="USDC" else tether)(a,m)
        for r in batch:
            costs[key(r)].append(verify(r,raw))
    results = []
    for r in read("simulation.csv",OUT):
        k = key(r)
        compare(len(costs[k]),r["trades"])
        compare(cash[k]-PLAN["initial_cash"],r["net"])
        results.append([*k,len(costs[k]),*np.sum(costs[k],axis=0)])
    check(len(costs)==len(results)==12,"Missing scenario")
    save_csv(OUT/"costs.csv","arm quote scenario trades gross fees slippage net",results)
    info = dict(confirmed=sum(map(len,costs.values())),archives=len(groups),accounts=len(results),
                result=digest(OUT/"result.json"),code=digest(Path(__file__)))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
