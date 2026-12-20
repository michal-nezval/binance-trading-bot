"""Reconcile the 20-day votes and the resulting trades with the raw Binance files."""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import numpy as np
from replay82 import OUT,SPEC,parent,load,read,PLAN,DATES,utc,save_csv,atomic,lower_priority,check,digest
from audit81 import inventory,verify,compare,ASSETS,TICKET


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    check(result["code"]==digest(Path("replay82.py")),"Stale code")
    for f,h in result["files"].items():
        check(digest(OUT/f)==h,"Changed result")
    mask,p = load(),parent()
    files = {(r["day"],r["asset"]):r for r in inventory(p)}
    matches = defaultdict(list)
    for r in read("matches.csv",OUT):
        matches[r["decision"],r["asset"]].append(r)
    votes = set()
    for r in read("decisions.csv",OUT):
        key = r["decision"],r["asset"]
        rows = matches.pop(key)
        check(len(rows)==len({v["past"][:10] for v in rows})==SPEC["days"],"Duplicated day")
        check(all(v["past"][:10]<=r["last_fit"]<r["quarter"]+"-01"<=key[0][:10] for v in rows),"Leak")
        wins = sum(v["label"]=="2" for v in rows)
        losses = sum(v["label"]=="0" for v in rows)
        net = sum(float(v["net_bp"]) for v in rows)
        compare(net/len(rows),r["mean_bp"])
        check((wins>losses and net>0)==(r["keep"]=="1"),"Wrong vote")
        if r["keep"]=="1":
            votes.add(key)
    check(not matches and votes=={(utc(int(DATES[d]+i*900000)),ASSETS[a]) for d,i,a in np.argwhere(mask)},"Mask")
    batches,results = defaultdict(list),defaultdict(list)
    trades = read("trades.csv",OUT)
    summaries = read("simulation.csv",OUT)
    check(len(summaries)==len(p)*len(PLAN["scenarios"]),"Missing accounts")
    for row in summaries:
        arm,s = row["arm"],row["scenario"]
        orders = [r for r in trades if (r["arm"],r["scenario"])==(arm,s)]
        compare(len(orders),row["trades"])
        cash,lock = PLAN["initial_cash"],""
        compare(row["missed"],0)
        check(not row["halt"],"Review halted account")
        for d,i,a in np.argwhere(p[arm]>0):
            decision = utc(int(DATES[d]+i*900000))
            if decision<=lock or (decision,ASSETS[a]) not in votes:
                continue
            r = orders.pop(0)
            check((decision,ASSETS[a])==(r["decision"],r["asset"]),"Different choice")
            compare(min(TICKET,cash*PLAN["limit"]),r["budget"])
            batches[decision[:10],r["asset"]].append(r)
            lock = r["last_attempt"]
            cash += float(r["net"])
        check(not orders,"Extra order")
        compare(cash-PLAN["initial_cash"],row["net"])
    with ProcessPoolExecutor(max_workers=3) as pool:
        for batch in pool.map(verify,[(files[k],part) for k,part in batches.items()]):
            for arm,s,*amounts in batch:
                results[arm,s].append(amounts)
    costs = []
    for row in summaries:
        key = row["arm"],row["scenario"]
        amounts = results[key]
        compare(len(amounts),row["trades"])
        total = np.sum(amounts,axis=0)
        compare(total[-1],row["net"])
        costs.append([*key,len(amounts),*total])
    save_csv(OUT/"costs.csv","arm scenario trades gross fees slippage net",costs)
    info = dict(confirmed=sum(map(len,results.values())),archives=len(batches),accepted=len(votes),
                result=digest(OUT/"result.json"),code=digest(Path(__file__)),verifier=digest(Path("audit81.py")))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
