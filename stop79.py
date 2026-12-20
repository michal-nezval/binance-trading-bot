"""Recheck price risk at every completed minute, keeping the original forecast and other exits."""
from pathlib import Path
import json
import numpy as np
from wide78 import OUT as BASE,ARMS,DATES,ASSETS,read,verify,lower_priority,save_csv,atomic,digest,check,utc
from replay40 import Account,load,PLAN,END,months,DAY,stamp,rates,execute as baseline,TICKET,LAST
from replay70 import SUMMARY,TRADE,compare
from attribution44 import intervals
from audit62 import minute

OUT = Path("reports/stop79")
SPEC = json.loads(Path("plan79.json").read_text())


def exit_at(close,i,first,px):
    threshold = px*(1-PLAN["stop"])
    for when in range(first+1,LAST*15+1):
        j = when-1
        if close[j]<=threshold:
            return when,"risk"
        if when%15==0 and when>=15*(i+3) and close[j]<close[j-15]<close[j-30]:
            return when,"decline"
    return LAST*15,"close"


def execute(day,a,i,budget,scenario,mark=False):
    delay,share,buy,sell = rates(scenario)
    first = i*15+delay
    px,volume = day[first,a,:2]
    paid = min(budget,volume*share*buy)
    if paid<=0 or budget<PLAN["minimum_submitted"]:
        return None
    qty = paid/(px*buy)
    close = day[:,a,3]
    when,reason = exit_at(close,i,first,px)
    sale = when+delay
    marks = list(qty*close[first:sale]*sell-paid)
    left,received = qty,0.
    for j in range(sale,1440):
        price,_,vol,c = day[j,a]
        take = min(left,share*vol/price)
        received += take*price
        left -= take
        marks.append((received+left*c)*sell-paid)
        if left<=qty*1e-12:
            left = 0.
            break
    marks[-1] = received*sell-paid
    return first,j,reason,paid,qty,left,received,marks[-1],marks


def original_orders(arm):
    groups = {}
    for r in read("trades.csv",BASE/arm):
        groups.setdefault((r["quote"],r["decision"][:10]),[]).append(r)
    return groups


def run(scores,excluded=None):
    meta = verify()
    accounts,fixed = {},[]
    old = {arm:original_orders(arm) for arm in ARMS}
    for q in ("USDC","USDT"):
        active = {}
        for arm in ARMS:
            for s in PLAN["scenarios"]:
                k = arm,q,s
                active[k] = Account(q,s,() if excluded is None else excluded[k])
        d = 0
        for m in months(PLAN["start"][:7],END):
            with load(meta,q,m) as data:
                panel = data["day"]
            for j,day in enumerate(panel):
                now = stamp(m+"-01")+DAY*j
                check(DATES[d]==now,"Shifted panel")
                for (arm,_,s),acc in active.items():
                    acc.day(now,scores[arm,q][d],day,order=execute)
                if excluded is None:
                    for arm in ARMS:
                        for r in old[arm].get((q,utc(now)[:10]),[]):
                            i,a = minute(r["decision"])//15,ASSETS.index(r["asset"])
                            budget,s = float(r["budget"]),r["scenario"]
                            ref = baseline(day,a,i,budget,s)
                            result = execute(day,a,i,budget,s)
                            compare(ref[7],r["net"])
                            compare(ref[3],result[3])
                            compare(ref[4],result[4])
                            delay = rates(s)[0]
                            stop,_ = exit_at(day[:,a,3],i,result[0],day[result[0],a,0])
                            earlier = stop%15!=0
                            if not earlier:
                                compare(ref[7],result[7])
                            fixed.append([arm,q,s,r["decision"],r["asset"],ref[2],result[2],int(earlier),
                                          stop+delay,ref[7],result[7],result[7]-ref[7]])
                d += 1
        check(d==len(DATES),"Incomplete calendar")
        accounts.update(active)
    return accounts,fixed


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    check(digest(BASE/"result.json")==SPEC["parent"],"Changed parent")
    meta = json.loads((BASE/"result.json").read_text())
    scores = {}
    for arm in ARMS:
        file = BASE/arm/"scores.npz"
        check(digest(file)==meta["inputs"][arm],"Changed forecasts")
        with np.load(file,allow_pickle=False) as data:
            np.testing.assert_array_equal(data["t"],DATES)
            for q in ("USDC","USDT"):
                scores[arm,q] = data[q]
    accounts,fixed = run(scores)
    reduced,_ = run(scores,{k:sorted(a.days,key=a.days.get,reverse=True)[:3] for k,a in accounts.items()})
    summary,orders,days,stats = [],[],[],[]
    for (arm,q,s),a in accounts.items():
        replay = reduced[arm,q,s]
        summary.append([arm,*a.summary(replay)])
        orders.extend([arm,*r] for r in a.trades)
        days.extend([arm,q,s,utc(d)[:10],v,replay.days[d]] for d,v in a.days.items())
        old = [r for r in read("days.csv",BASE/arm) if r["quote"]==q and r["scenario"]==s]
        np.testing.assert_array_equal([stamp(r["day"]) for r in old],DATES)
        net = np.array(list(a.days.values()))
        change = net-np.array([float(r["net"]) for r in old])
        _,ci,n = intervals(np.column_stack((np.ones(len(DATES)),net,change)))
        for j,(label,v) in enumerate((("net",net),("difference",change))):
            stats.append([arm,q,s,label,v.sum(),v[DATES>=stamp("2026-01-01")].sum(),*(len(DATES)*ci[:,j]),n])
        if s=="normal" and q=="USDC":
            print(*summary[-1])
    save_csv(OUT/"simulation.csv","arm "+SUMMARY,summary)
    save_csv(OUT/"trades.csv","arm "+TRADE,orders)
    save_csv(OUT/"days.csv","arm quote scenario day net replay_ex3",days)
    save_csv(OUT/"fixed.csv","arm quote scenario decision asset old_reason new_reason earlier sale_minute old_net new_net delta",fixed)
    save_csv(OUT/"intervals.csv","arm quote scenario metric total net_2026 lo hi draws",stats)
    passed = all(row[-1] for row in summary if row[0]=="joint") and all(
             min(row[4:7])>0 for row in stats if row[:3]==["joint","USDC","normal"])
    files = ("simulation.csv","days.csv","fixed.csv","trades.csv","intervals.csv")
    atomic(OUT/"result.json",json.dumps(dict(spec=SPEC,passed=bool(passed),code=digest(Path(__file__)),
           files={f:digest(OUT/f) for f in files}),indent=2))


if __name__=="__main__":
    main()
