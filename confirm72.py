"""First closed-minute move with fresh execution latency after confirmation."""
from pathlib import Path
import json
import numpy as np
from limit71 import (OUT as CONTROL,ASSETS,DATES,PLAN,MIN,stamp,utc,digest,check,compare,read,atomic,
                     save_csv,lower_priority,original,prepare,consume,rates,sell_time,intervals,
                     Account,SUMMARY,TRADE,execute as immediate)

OUT = Path("reports/confirm72")
SPEC = json.loads(Path("plan72.json").read_text())


def barrier(prior,raw,start,delay):
    base = raw[start-1,3] if start else prior
    # j closes at j+1. Both the delay and a whole entry minute must still fit.
    for j in range(start,start+14-delay):
        if raw[j,6]<=0:
            continue
        if raw[j,3]>=base*(1+SPEC["move"]):
            return "up",j+1
        if raw[j,3]<=base*(1-SPEC["move"]):
            return "down",j+1
    return "none",None


def purchase(info,i,budget,scenario):
    prior,raw,(buys,sells) = info
    start = int(i)*15
    delay,share,buy,sell = rates(scenario)
    side,when = barrier(prior,raw,start,delay)
    if when is None:
        return side,when,None
    first = when+delay
    entry = consume(buys[:3],first,first+1,budget/buy,share,True)
    if entry is None:
        return side,when,None
    spent,qty,_,_ = entry
    paid = min(spent*buy,budget)
    close = raw[:,3]
    trigger,reason = sell_time(close,start,spent/qty)
    sale = trigger+delay
    check(start<when<first<start+15<=trigger,"Clock collision")
    marks = list(qty*close[first:sale]*sell-paid)
    left,received = qty,0.
    for j in range(sale,1440):
        leg = consume(sells[:3],j,j+1,left,share,False)
        if leg is not None:
            left -= leg[0]
            received += leg[1]
        marks.append((received+left*close[j])*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    marks[-1] = received*sell-paid
    return side,when,(first,j,reason,paid,qty,left,received,marks[-1],marks)


def run(p,cache,method,s,excluded=()):
    a = Account("USDC",s,excluded)
    a.decisions = []
    for day in DATES:
        day = int(day)
        rejected = 0
        def place(_,asset,i,budget,scenario,mark):
            nonlocal rejected
            info = cache[day,asset]
            side,when = barrier(info[0],info[1],15*i,rates(scenario)[0])
            fill = None
            if side==method:
                fill = purchase(info,i,budget,scenario)[2]
            else:
                rejected += 1
            a.decisions.append([method,s,utc(day+i*900000),ASSETS[asset],side,when,int(fill is not None)])
            return fill
        a.day(day,p[len(a.days)],None,order=place)
        a.missed -= rejected
    return a


def fixed(cache):
    rows = []
    for r in read("trades.csv",CONTROL):
        if (r["method"],r["scenario"])!=("market","normal"):
            continue
        decision = r["decision"]
        i = int(decision[11:13])*4+int(decision[14:])//15
        info = cache[stamp(decision[:10]),ASSETS.index(r["asset"])]
        budget = float(r["budget"])
        ref = immediate(info,i,budget,"normal","market")[0]
        compare(ref[7],r["net"])
        side,when,new = purchase(info,i,budget,"normal")
        timed = 0. if new is None else new[7]
        rows.append([decision,r["asset"],side,when,ref[7],timed,timed if side=="up" else 0.,
                     timed if side=="down" else 0.,int(new is not None)])
    save_csv(OUT/"fixed.csv","decision asset side confirmation_minute original after_move up down filled",rows)


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    check(digest(CONTROL/"result.json")==SPEC["control"],"Changed model 71")
    record = json.loads((CONTROL/"result.json").read_text())
    for f,h in record["files"].items():
        check(digest(CONTROL/f)==h,"Changed results")
    for f,h in record["sources"].items():
        check(digest(Path(f))==h,"Changed execution")
    p = original()
    cache,facts = prepare(p)
    check(len(facts)==len(read("coverage.csv",CONTROL)),"Coverage changed")
    fixed(cache)
    summaries,orders,ledger,stats,decisions = [],[],[],[],[]
    for s in PLAN["scenarios"]:
        days = [r for r in read("days.csv",CONTROL) if r["method"]=="market" and r["scenario"]==s]
        np.testing.assert_array_equal([stamp(r["day"]) for r in days],DATES)
        base = np.array([float(r["net"]) for r in days])
        for m in ("up","down"):
            a = run(p,cache,m,s)
            reduced = run(p,cache,m,s,sorted(a.days,key=a.days.get,reverse=True)[:3])
            row = a.summary(reduced)
            print(m,*row,flush=True)
            summaries.append([m,*row])
            orders.extend([m,*r] for r in a.trades)
            decisions.extend(a.decisions)
            ledger.extend([m,s,utc(d)[:10],v,reduced.days[d]] for d,v in a.days.items())
            net = np.array(list(a.days.values()))
            _,ci,n = intervals(np.column_stack([np.ones(len(DATES)),net,net-base]))
            for j,label in enumerate(("net","difference")):
                stats.append([m,s,label,(net if j==0 else net-base).sum(),*(len(DATES)*ci[:,j]),n])
    save_csv(OUT/"simulation.csv","method "+SUMMARY,summaries)
    save_csv(OUT/"trades.csv","method "+TRADE,orders)
    save_csv(OUT/"decisions.csv","method scenario decision asset side confirmation_minute filled",decisions)
    save_csv(OUT/"days.csv","method scenario day net replay_ex3",ledger)
    save_csv(OUT/"intervals.csv","method scenario metric total lo hi draws",stats)
    passed = all(r[-1] for r in summaries if r[0]=="up") and all(r[4]>0 for r in stats if r[:2]==["up","normal"])
    files = ("simulation.csv","trades.csv","days.csv","intervals.csv","decisions.csv","fixed.csv")
    atomic(OUT/"result.json",json.dumps(dict(usdc_stage=bool(passed),code=digest(Path(__file__)),spec=SPEC,
           files={f:digest(OUT/f) for f in files}),indent=2))
    return cache


if __name__=="__main__":
    main()
