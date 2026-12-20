"""Rebuild fills from raw ZIPs and attribute paired price changes separately from costs."""
from concurrent.futures import ProcessPoolExecutor
from collections import defaultdict
from datetime import datetime
import json
import math
import numpy as np
from minute61 import OUT,COST,ASSETS,PLAN,CLOSE,QUOTES,save_csv,read,check,compare,lower_priority,digest,atomic
from intraday40 import circle,tether,TICKET


def reference(rows,a,h,close=False):
    eligible = (rows[:,:,5]>0).all(0)
    if not eligible[a] or eligible.sum()<5:
        return None
    px = rows[:,:,3] if close else np.divide(rows[:,:,5],rows[:,:,4],out=rows[:,:,0].copy(),where=rows[:,:,4]>0)
    eligible[a] = False
    rate = np.exp(np.median(np.log(px[h,eligible]/px[1-h,eligible])))
    return px[1-h,a]*rate


def audit_one(panel,r,before):
    decision,entry,last = (datetime.fromisoformat(r[k]) for k in ("decision","entry","last_attempt"))
    check(decision.date()==entry.date()==last.date(),"Overnight")
    offset = 1+1440*(decision.day-1)
    h,a = QUOTES.index(r["quote"]),ASSETS.index(r["asset"])
    start = decision.hour*60+decision.minute
    prior = panel[:,offset+start-1]
    ref = reference(prior,a,h,True)
    price_gap = 10000*math.log(ref/prior[h,a,3])
    compare(price_gap-COST,r["forecast_bp"])
    for other in range(len(ASSETS)):
        base = reference(prior,other,h,True)
        if base:
            check(10000*math.log(base/prior[h,other,3])<=price_gap+1e-8,"Better signal available")
    day = panel[:,offset:offset+1440]
    data = day[h,:,a]
    delay,share,slip = PLAN["scenarios"][r["scenario"]]
    fee = PLAN["fee"]
    first = start+delay
    compare(first,entry.hour*60+entry.minute)
    budget = min(TICKET,before*PLAN["limit"])
    compare(budget,r["budget"])
    price = data[first,5]/data[first,4]
    spent = min(share*data[first,7],budget/(1+slip)/(1+fee))
    quantity = spent/price
    compare(quantity,r["qty"])
    compare(spent*(1+slip)*(1+fee),r["cost"])
    ends = np.arange(start+15,CLOSE+1,15)
    closes = data[ends-1,3]
    lower = np.diff(closes)<0
    decline = ends[2:][lower[:-1]&lower[1:]]
    risk = ends[closes<=price*(1-PLAN["stop"])]
    options = [(CLOSE,2,"close")]
    if len(risk) or data[CLOSE-1,3]<=price*(1-PLAN["stop"]):
        options.append((int(risk[0]) if len(risk) else CLOSE,0,"risk"))
    if len(decline):
        options.append((int(decline[0]),1,"decline"))
    when,_,reason = min(options)
    check(reason==r["reason"],"Exit trigger mismatch")
    sale = when+delay
    v = data[sale:]
    px = np.divide(v[:,5],v[:,4],out=v[:,0].copy(),where=v[:,4]>0)
    cum = np.minimum(quantity,(share*(v[:,5]-v[:,7])/px).cumsum())
    end = int(np.searchsorted(cum,quantity*(1.-1e-12)))
    check(end<len(cum) and float(r["residual"])==0,"Unfinished")
    compare(sale+end,last.hour*60+last.minute)
    sizes = np.diff(np.r_[0.,cum[:end+1]])
    proceeds = sizes@px[:end+1]
    compare(proceeds,r["proceeds_before_costs"])
    gross = proceeds-spent
    costs = fee*(spent*(1+slip)+proceeds*(1-slip))+slip*(spent+proceeds)
    net = gross-costs
    compare(net,r["net"])
    bench = reference(day[:,first],a,h)
    matched,move,convergence = 0.,0.,0.
    for j in np.flatnonzero(sizes>0):
        exit_ref = reference(day[:,sale+j],a,h)
        if bench is None or exit_ref is None:
            continue
        matched += sizes[j]*(px[j]-price)
        move += sizes[j]*(exit_ref-bench)
        convergence += sizes[j]*((px[j]-exit_ref)+(bench-price))
    compare(move+convergence,matched)
    return [r["quote"],r["scenario"],r["decision"],r["asset"],gross,move,convergence,gross-matched,costs,net]


def group(job):
    m,rows = job
    panel = np.stack([np.stack([reader(a,m) for a in ASSETS],axis=1) for reader in (circle,tether)])
    if any(r["decision"][8:]=="01 00:00" for r,_ in rows):
        month = int(m[5:])
        prev = f"{int(m[:4])-(month==1)}-{(month-2)%12+1:02d}"
        last = np.array([[reader(a,prev)[-1] for a in ASSETS] for reader in (circle,tether)])
    else:
        last = np.full_like(panel[:,0],np.nan)
    panel = np.concatenate((last[:,None],panel),axis=1)
    return [audit_one(panel,r,before) for r,before in rows]


def main():
    lower_priority()
    check(digest(OUT/"trades.csv")==json.loads((OUT/"result.json").read_text())["trades"],"Changed trades")
    groups,cash,prev = defaultdict(list),{},{}
    for r in read("trades.csv",OUT):
        k = r["quote"],r["scenario"]
        when = r["decision"]
        check(prev.get(k,"")<when,"Overlap")
        prev[k] = r["last_attempt"]
        before = cash.get(k,PLAN["initial_cash"])
        cash[k] = before+float(r["net"])
        groups[when[:7]].append((r,before))
    with ProcessPoolExecutor(4,initializer=lower_priority) as pool:
        rows = [r for batch in pool.map(group,groups.items()) for r in batch]
    totals = []
    for r in read("simulation.csv",OUT):
        k = r["quote"],r["scenario"]
        values = [v[4:] for v in rows if tuple(v[:2])==k]
        compare(len(values),r["trades"])
        compare(cash[k]-PLAN["initial_cash"],r["net"])
        total = np.sum(values,axis=0)
        compare(total[-1],r["net"])
        totals.append([*k,len(values),*total])
    fields = "gross reference_move convergence unmatched_gross costs net"
    save_csv(OUT/"attribution.csv","quote scenario decision asset "+fields,rows)
    save_csv(OUT/"totals.csv","quote scenario trades "+fields,totals)
    atomic(OUT/"audit.json",json.dumps(dict(confirmed=len(rows),scenarios=len(totals),months=len(groups)),indent=2))
    print(totals)


if __name__=="__main__":
    main()
