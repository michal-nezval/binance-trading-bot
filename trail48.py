"""Matched fills and independent cash accounts under the frozen ATR exit."""
from collections import defaultdict
from pathlib import Path
from functools import partial
import json
import math
import numpy as np
from intraday40 import (PLAN, ASSETS, LAST, TICKET, DAY, END, months, utc, stamp, digest, execute,
                        rates, lower_priority, atomic)
from walk40 import LEFT, RIGHT, load, verify, save_csv
from replay40 import Account
from verify40 import read,check,compare
from attribution44 import intervals

SPEC = json.loads(Path("plan48.json").read_text())
OUT = Path("reports/trail48")
DATES = np.arange(LEFT,RIGHT,DAY,dtype=np.int64)
SUMMARY = "quote scenario days trades wins trades_2026 net net_2026 ex3 dd_pct missed partial unfinished halt reduced_halt excluded passed"
TRADE = "quote scenario decision entry last_attempt asset forecast_bp reason budget cost qty residual proceeds_before_costs net"


def widths(bars):
    """Fifteen prior bars for 14 true ranges. Current bar cannot enter its own threshold."""
    if len(bars)<111 or (len(bars)-15)%96 or not np.isfinite(bars).all():
        raise ValueError("Incomplete history")
    hi,lo,cl = (bars[:,:,i] for i in (1,2,3))
    tr = np.maximum(hi[1:],cl[:-1])-np.minimum(lo[1:],cl[:-1])
    windows = np.lib.stride_tricks.sliding_window_view(tr,14,axis=0)
    frac = windows[:-1].mean(axis=-1)/cl[14:-1]
    distance = np.clip(SPEC["multiple"]*frac,SPEC["minimum"],SPEC["maximum"])
    return distance.reshape(-1,96,len(ASSETS))[:,:LAST]


def trigger(closes,price,width):
    if not SPEC["minimum"]<=width<=SPEC["maximum"] or not len(closes):
        raise ValueError("Invalid stop")
    peak = price
    for k,close in enumerate(closes,1):
        peak = max(peak,close)
        if close<=price*(1-PLAN["stop"]):
            return k,"risk"
        if close<=peak*(1-width):
            return k,"trail"
    return len(closes),"close"


def trailing(day,asset,i,budget,scenario="normal",mark=False,*,width):
    if not (0<=i<LAST and 0<=asset<len(ASSETS) and 0<budget<=TICKET and len(day)==1440):
        raise ValueError("Invalid intraday order")
    delay,share,buy,sell = rates(scenario)
    first = i*15+delay
    price,vol = day[first,asset,:2]
    paid = min(budget,vol*share*buy)
    if budget<PLAN["minimum_submitted"] or paid<=0:
        return None
    qty = paid/(price*buy)
    steps,reason = trigger(day[i*15+14:LAST*15:15,asset,3],price,width[i,asset])
    sale = first+steps*15
    path = list(qty*day[first:sale,asset,3]*sell-paid) if mark else None
    left = qty
    value = 0.
    for j in range(sale,len(day)):
        px,_,turnover,close = day[j,asset]
        take = min(left,share*turnover/px)
        left -= take
        value += take*px
        if mark:
            path.append((value+left*close)*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    net = value*sell-paid
    if mark:
        path[-1] = net
    return first,j,reason,paid,qty,left,value,net,path


def market_days(meta,q):
    with load(meta,q,"2024-12") as data:
        prior = data["bars"][-15:]
    count = 0
    for m in months(PLAN["start"][:7],END):
        with load(meta,q,m) as data:
            panel,bars = data["day"],data["bars"]
        w = widths(np.concatenate((prior,bars)))
        prior = bars[-15:]
        check(len(w)==len(panel),"Misaligned widths")
        for i,day in enumerate(panel):
            now = stamp(m+"-01")+i*DAY
            check(now==DATES[count],"Invalid date")
            yield count,int(now),day,w[i]
            count += 1
    check(count==len(DATES),"Incomplete evaluation")


def frozen():
    p,buys,days = {},defaultdict(list),{}
    for name,(sha,ledger) in SPEC["models"].items():
        path = Path("reports")/name
        check(sha==digest(path/"scores.npz") and ledger==digest(path/"trades.csv"),"Control changed")
        with np.load(path/"scores.npz",allow_pickle=False) as scores:
            np.testing.assert_array_equal(scores["t"],DATES)
            for q in ("USDC","USDT"):
                p[name,q]=scores[q]
        for row in read("trades.csv",path):
            buys[name,row["quote"],row["decision"][:10]].append(row)
        for row in read("days.csv",path):
            days[name,row["quote"],row["scenario"],row["day"]]=float(row["net"])
    return p,buys,days


def paired(day,w,r):
    a = ASSETS.index(r["asset"])
    i = int(r["decision"][11:13])*4+int(r["decision"][14:])//15
    args = day,a,i,float(r["budget"]),r["scenario"]
    old = execute(*args)
    new = trailing(*args,width=w)
    for result in (old,new):
        check(result is not None,"Missing original purchase")
        compare(result[3],r["cost"])
        compare(result[4],r["qty"])
    compare(old[7],r["net"])
    check(old[2]==r["reason"],"Control trigger mismatch")
    return [r["decision"],r["asset"],old[2],new[2],w[i,a],old[1]-old[0],new[1]-new[0],
            old[7],new[7],new[7]-old[7],new[5]]


def uncertainty(values):
    mean,bounds,_ = intervals(np.column_stack((np.ones(len(values)),values)))
    return [mean[0]*len(values),*(bounds[:,0]*len(values))]


def main():
    lower_priority()
    meta = verify()
    OUT.mkdir(exist_ok=True,parents=True)
    scores,buys,days = frozen()
    keys = [(name,q,s) for name in SPEC["models"] for q in ("USDC","USDT") for s in PLAN["scenarios"]]
    accounts = {k:Account(k[1],k[2]) for k in keys}
    fixed = defaultdict(list)
    for q in ("USDC","USDT"):
        for idx,now,day,w in market_days(meta,q):
            date = utc(now)[:10]
            order = partial(trailing,width=w)
            for name in SPEC["models"]:
                for r in buys.get((name,q,date),()):
                    fixed[name,q,r["scenario"]].append(paired(day,w,r))
                for s in PLAN["scenarios"]:
                    accounts[name,q,s].day(now,scores[name,q][idx],day,order=order)
        print("Full replay",q,flush=True)
    reduced = {k:Account(k[1],k[2],sorted(a.days,key=a.days.get,reverse=True)[:3]) for k,a in accounts.items()}
    for q in ("USDC","USDT"):
        for idx,now,day,w in market_days(meta,q):
            order = partial(trailing,width=w)
            for name in SPEC["models"]:
                for s in PLAN["scenarios"]:
                    reduced[name,q,s].day(now,scores[name,q][idx],day,order=order)
    results,trades,ledger,contrast = [],[],[],[]
    for k in keys:
        name,q,s = k
        a = accounts[k]
        results.append([name,*a.summary(reduced[k])])
        trades.extend([[name,*r] for r in a.trades])
        original = np.array([days[k+(utc(int(d))[:10],)] for d in DATES])
        active = np.array(list(a.days.values()))
        paired_net = np.zeros(len(DATES))
        for r in fixed[k]:
            paired_net[(stamp(r[0][:10])-LEFT)//DAY] += r[8]
        compare(original.sum(),math.fsum(r[7] for r in fixed[k]))
        for j,d in enumerate(DATES):
            ledger.append([*k,utc(int(d))[:10],original[j],paired_net[j],active[j],reduced[k].days[d]])
        contrast.append([*k,len(fixed[k]),len(a.trades),original.sum(),paired_net.sum(),active.sum(),
                         sum(r[-1]>0 for r in fixed[k]),sum(r[6]>r[5] for r in fixed[k]),
                         np.median([r[5] for r in fixed[k]]),np.median([r[6] for r in fixed[k]]),
                         *uncertainty(paired_net-original),*uncertainty(active-original)])
        if q=="USDC" and s=="normal":
            print(contrast[-1],flush=True)
    save_csv(OUT/"simulation.csv","model "+SUMMARY,results)
    save_csv(OUT/"trades.csv","model "+TRADE,trades)
    prefix = "model quote scenario "
    save_csv(OUT/"days.csv",prefix+"day original fixed account ex3",ledger)
    save_csv(OUT/"fixed.csv",prefix+"decision asset old_reason reason width old_minutes minutes old_net net delta residual",
             ([*k,*r] for k in keys for r in fixed[k]))
    save_csv(OUT/"compare.csv",prefix+"entries new_entries original fixed account unfinished longer old_median_minutes median_minutes fixed_difference fixed_p025 fixed_p975 account_difference account_p025 account_p975",contrast)
    passed = {m:all(bool(r[-1]) for r in results if r[0]==m) for m in SPEC["models"]}
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,passed=passed,source=digest(Path(__file__)),
           replay=digest(Path("replay40.py")),trades=digest(OUT/"trades.csv")),indent=2))


if __name__=="__main__":
    main()
