"""Reconstruct onset sets and BTC cashflows from original one-minute ZIPs."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import numpy as np
from intraday40 import circle,tether,TICKET
from shock62 import (ASSETS,BTC,OUT,RULES,PLAN,DAY,END,LIMIT,read,stamp,utc,digest,atomic,lower_priority,
                     check,compare,months,save_csv)


def independent(data):
    # Six previous closes followed by the current day. Group by most recent reset.
    j = np.arange(LIMIT)+5
    c = data[:,:,3]
    valid = (data[:,:,5]>0).all(1)
    ok = valid[j]&valid[j-5]&valid[j-1]
    move = c[j]/c[j-5]-1.
    med = np.median(move,axis=1)
    result = []
    ix = np.arange(LIMIT)
    for sign,method in [(-1,"drop"),(1,"rise")]:
        clear = (~ok)|(med*sign<=0)
        group = np.maximum.accumulate(np.where(clear,ix,-1))
        target = np.flatnonzero(ok&(med*sign>=RULES["drop"])&((move*sign>0).sum(1)>=RULES["quorum"]))
        _,first = np.unique(group[target],return_index=True)
        for i in target[first]:
            result.append((method,int(i),int(i)))
            if sign<0:
                for k in range(i+1,LIMIT):
                    if not ok[k]:
                        break
                    if (c[j[k]]>c[j[k]-1]).sum()>=RULES["quorum"]:
                        result.append(("rebound",k,int(i)))
                        break
                    if clear[k]:
                        break
    return result


def minute(s):
    return int(s[11:13])*60+int(s[14:])


def reconcile(day,r,before):
    start = minute(r["decision"])
    delay,share,slip = PLAN["scenarios"][r["scenario"]]
    first = start+delay
    check(r["entry"][:10]==r["last_attempt"][:10]==r["decision"][:10],"Cross-day fill")
    compare(first,minute(r["entry"]))
    fee = PLAN["fee"]
    budget = min(TICKET,before*PLAN["limit"])
    price = day[first,5]/day[first,4]
    spent = min(budget/(1+slip)/(1+fee),day[first,7]*share)
    qty = spent/price
    compare(budget,r["budget"])
    compare(qty,r["qty"])
    compare(spent*(1+slip)*(1+fee),r["cost"])
    end = PLAN["last_sell_decision"]*15
    ids = np.arange(start+15,end+1,15)
    close = day[ids-1,3]
    declines = np.diff(close)<0
    decline = ids[2:][declines[:-1]&declines[1:]]
    stops = np.unique(np.r_[ids,end])
    risk = stops[day[stops-1,3]<=price*(1-PLAN["stop"])]
    when,_,reason = min([(end,2,"close")]+[(x,0,"risk") for x in risk[:1]]+[(x,1,"decline") for x in decline[:1]])
    check(reason==r["reason"],"Exit condition mismatch")
    sale = int(when)+delay
    book = day[sale:]
    px = np.divide(book[:,5],book[:,4],out=book[:,0].copy(),where=book[:,4]>0)
    cumulative = np.minimum(qty,(share*(book[:,5]-book[:,7])/px).cumsum())
    last = min(len(book)-1,int(np.searchsorted(cumulative,qty*(1.-1e-12))))
    compare(sale+last,minute(r["last_attempt"]))
    compare(qty-cumulative[last],r["residual"])
    proceeds = np.diff(np.r_[0.,cumulative[:last+1]])@px[:last+1]
    compare(proceeds,r["proceeds_before_costs"])
    fees = fee*(spent*(1+slip)+proceeds*(1-slip))
    slip_cost = slip*(spent+proceeds)
    gross = proceeds-spent
    compare(gross-fees-slip_cost,r["net"])
    return [gross,fees,slip_cost,gross-fees-slip_cost]


def verify_month(job):
    m,rows = job
    month = int(m[5:])
    prev = f"{int(m[:4])-(month==1)}-{(month-2)%12+1:02d}"
    raw = np.stack([tether(a,m) for a in ASSETS],axis=1)
    btc = circle("BTC",m)
    before = np.stack([tether(a,prev)[-6:] for a in ASSETS],axis=1)
    data = np.concatenate((before,raw))
    events,costs = [],[]
    for d in range(len(raw)//1440):
        now = stamp(m+"-01")+d*DAY
        panel = data[d*1440:(d+1)*1440+6]
        events.extend((name,utc(now+i*60000),utc(now+k*60000)) for name,i,k in independent(panel))
    for r,cash in rows:
        start = (int(r["decision"][8:10])-1)*1440
        day = (btc if r["quote"]=="USDC" else raw[:,BTC])[start:start+1440]
        costs.append((key(r),reconcile(day,r,cash)))
    return events,costs


def key(r):
    return r["method"],r["quote"],r["scenario"]


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    for p in ("signals","trades"):
        check(result[p]==digest(OUT/(p+".csv")),"Changed ledger")
    proposed = read("signals.csv",OUT)
    wanted = [(r["method"],r["decision"],r["onset"]) for r in proposed]
    allowed = {(r["method"],r["decision"]):abs(float(r["onset_bp"])) for r in proposed}
    cash,prev,groups,totals = {},{},defaultdict(list),defaultdict(list)
    for r in read("trades.csv",OUT):
        k = key(r)
        when = r["decision"]
        check(r["asset"]=="BTC" and prev.get(k,"")<when,"Wrong asset or overlap")
        compare(allowed[r["method"],when],r["onset_size_bp"])
        prev[k] = r["last_attempt"]
        before = cash.get(k,PLAN["initial_cash"])
        cash[k] = before+float(r["net"])
        groups[when[:7]].append((r,before))
    events = []
    with ProcessPoolExecutor(4,initializer=lower_priority) as pool:
        for batch,rows in pool.map(verify_month,[(m,groups[m]) for m in months("2025-01",END)]):
            events.extend(batch)
            for k,values in rows:
                totals[k].append(values)
    check(sorted(events)==sorted(wanted),"Missing or extra signals")
    summary = []
    for r in read("simulation.csv",OUT):
        k = key(r)
        compare(len(totals[k]),r["trades"])
        compare(cash[k]-PLAN["initial_cash"],r["net"])
        values = np.sum(totals[k],axis=0)
        compare(values[-1],r["net"])
        summary.append([*k,len(totals[k]),*values])
    check(len(summary)==18,"Missing scenarios")
    save_csv(OUT/"costs.csv","method quote scenario trades gross fees slippage net",summary)
    report = dict(confirmed=sum(map(len,totals.values())),signals=len(events),scenarios=len(summary),
                  source=digest(Path(__file__)))
    atomic(OUT/"audit.json",json.dumps(report,indent=2))
    print(report)


if __name__=="__main__":
    main()
