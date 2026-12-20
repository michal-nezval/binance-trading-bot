"""Reconstruct free decision slots, cash and trades from source candles, independent of Portfolio."""
from collections import defaultdict,deque
from pathlib import Path
import json
import numpy as np
from replay70 import (OUT,SPEC,ARMS,signals,DATES,LAST,ASSETS,PLAN,DAY,END,TICKET,months,
                      utc,stamp,check,digest,atomic,read,compare,lower_priority,save_csv)
from verify40 import circle,tether,reconcile
from attribution44 import intervals


def key(r):
    return tuple(r[c] for c in ("model","arm","quote","scenario"))


def schedule(scores,delta,summary,decisions,trades):
    model,arm,q,s = key(summary)
    halt = summary["halt"].split(" ",1)[-1]
    proposed = scores[model,q]
    locked = ""
    cash = PLAN["initial_cash"]
    missed = 0
    for d,i in np.argwhere(proposed.max(2)>0):
        i = int(i)
        when = utc(int(DATES[d])+i*900000)
        if when<=locked or (halt and when>halt):
            continue
        a = int(proposed[d,i].argmax())
        advantage = delta[q][d,i,a]
        r = decisions.popleft()
        check((when,ASSETS[a])==(r["decision"],r["asset"]),"Wrong proposal")
        compare(r["advantage_bp"],advantage)
        if arm=="recheck" and advantage<=0:
            action = "skip"
        elif arm=="later" or (arm=="choose" and advantage<=0):
            action = "expire" if i==LAST-1 else "delay"
        else:
            action = "buy"
        check(r["action"]==action,"Wrong timing")
        if action in ("expire","skip"):
            check(not r["scheduled"] and r["filled"]=="0","Order despite veto")
            continue
        release = i+int(action=="delay")
        locked = utc(int(DATES[d])+release*900000)
        check(r["scheduled"]==locked,"Wrong order slot")
        if r["filled"]=="0":
            missed += 1
            yield (q,when[:7],ASSETS[a]),(None,locked,cash)
            continue
        trade = trades.popleft()
        check(trade["decision"]==when and trade["asset"]==ASSETS[a],"Unexpected order")
        compare(trade["forecast_bp"],proposed[d,i,a])
        check(locked<trade["entry"]<=trade["last_attempt"],"Early fill")
        yield (q,when[:7],ASSETS[a]),(trade,locked,cash)
        locked = trade["last_attempt"]
        cash += float(trade["net"])
    check(not decisions and not trades,"Unmatched records")
    compare(missed,summary["missed"])
    compare(cash-PLAN["initial_cash"],summary["net"])
    if halt:
        check(halt==locked,"Incorrect stop")


def ledger(accounts):
    scores,delta = signals()
    logs,orders,groups = defaultdict(deque),defaultdict(deque),defaultdict(list)
    for r in read("decisions.csv",OUT):
        logs[key(r)].append(r)
    for r in read("trades.csv",OUT):
        orders[key(r)].append(r)
    for k,r in accounts.items():
        compare(len(orders[k]),r["trades"])
        for market,record in schedule(scores,delta,r,logs[k],orders[k]):
            groups[market].append((k,*record))
    check(not any(logs.values()) and not any(orders.values()),"Unverified rows")
    totals = defaultdict(list)
    for (q,month,asset),batch in groups.items():
        price = (circle if q=="USDC" else tether)(asset,month)
        for k,r,scheduled,cash in batch:
            if r is None:
                minute = (int(scheduled[8:10])-1)*1440+int(scheduled[11:13])*60+int(scheduled[14:])
                compare(price[minute+PLAN["scenarios"][k[-1]][0],7],0)
                continue
            _,values = reconcile(dict(r,decision=scheduled),price,cash)
            totals[k].append(values)
    results = []
    for k,r in accounts.items():
        vals = np.asarray(totals[k]).reshape(-1,9)
        compare(len(vals),r["trades"])
        compare(vals[:,4].sum(),r["net"])
        compare(vals[:,6].sum(),r["partial"])
        results.append([*k,len(vals),*vals[:,:5].sum(0)])
    save_csv(OUT/"costs.csv","model arm quote scenario trades paid gross fees slippage net",results)
    return dict(archives=len(groups),confirmed=sum(len(v) for v in totals.values()))


def bounds(accounts):
    days = defaultdict(list)
    for r in read("days.csv",OUT):
        days[key(r)].append(r)
    net = {}
    for k,r in accounts.items():
        np.testing.assert_array_equal([stamp(v["day"]) for v in days[k]],DATES)
        net[k] = np.array([float(v["net"]) for v in days[k]])
        compare(net[k].sum(),r["net"])
        compare(net[k][DATES>=stamp("2026-01-01")].sum(),r["net_2026"])
        compare(sum(float(v["replay_ex3"]) for v in days[k]),r["ex3"])
    stats = []
    for model in SPEC["controls"]:
        values = {arm:net[model,arm,"USDC","normal"] for arm in ARMS}
        for arm in ARMS:
            change = values[arm]
            tests = [change,change-values["now"],change-values["later"]]
            _,limits,n = intervals(np.column_stack([np.ones(len(DATES)),*tests]))
            for j,label in enumerate(("net","vs_now","vs_later")):
                stats.append([model,arm,label,tests[j].sum(),*(len(DATES)*limits[:,j]),n])
    save_csv(OUT/"intervals.csv","model arm metric total lo hi draws",stats)
    selected = SPEC["primary"],"choose"
    passed = all(int(r["passed"])==1 for k,r in accounts.items() if k[:2]==selected)
    positive = all(row[4]>0 for row in stats if tuple(row[:2])==selected)
    normal = {arm:accounts[SPEC["primary"],arm,"USDC","normal"] for arm in ARMS}
    better = all(float(normal["choose"][metric])>float(normal[arm][metric])
                 for arm in ("now","later") for metric in ("net","net_2026"))
    return dict(all_six=passed,positive_bounds=positive,better=better,passed=bool(passed and positive and better))


def main():
    lower_priority()
    record = json.loads((OUT/"replay.json").read_text())
    check(record["code"]==digest(Path("replay70.py")),"Stale replay")
    for f,h in record["files"].items():
        check(digest(OUT/f)==h,"Changed replay data")
    rows = read("simulation.csv",OUT)
    accounts = {key(r):r for r in rows}
    expected = {(m,a,q,s) for m in SPEC["controls"] for a in ARMS for q in ("USDC","USDT") for s in PLAN["scenarios"]}
    check(set(accounts)==expected and len(rows)==len(expected),"Missing scenarios")
    result = dict(**bounds(accounts),**ledger(accounts),accounts=len(accounts),code=digest(Path(__file__)))
    atomic(OUT/"audit.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    main()
