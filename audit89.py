"""Reprice orders from ZIPs and verify that each affordable entry was taken or had no prints."""
from pathlib import Path
from collections import defaultdict,deque
import json
import numpy as np
from replay89 import signals,OUT,ARMS,PLAN,CASH,ASSETS,DATES,check,compare,lower_priority,digest,utc,save_csv,atomic
from audit79 import circle,verify,minute
from verify40 import read


def main():
    lower_priority()
    result = json.loads((OUT/"result.json").read_text())
    for f,h in result["sources"].items():
        check(digest(Path(f))==h,"Stale code")
    for f,h in result["files"].items():
        check(digest(OUT/f)==h,"Changed results")
    forecasts,old = signals()
    orders,files,totals = defaultdict(deque),defaultdict(list),defaultdict(list)
    def key(r):
        return r["arm"],r["mode"],r["scenario"]
    for r in read("trades.csv",OUT):
        orders[key(r)].append(r)
    summaries = read("simulation.csv",OUT)
    expected = {(arm,mode,s) for arm in ARMS for mode in ("guard","stress","outside") for s in PLAN["scenarios"]}
    check(len(summaries)==len(expected) and {key(r) for r in summaries}==expected,"Incomplete accounts")
    for row in summaries:
        arm,mode,s = k = key(row)
        p,tickets = forecasts[arm]
        cash,lock,missed = CASH,"",0
        compare(len(orders[k]),row["trades"])
        for d,i,a in np.argwhere(p>0):
            decision = utc(int(DATES[d]+i*900000))
            if decision<=lock or (mode=="outside" and old[d]):
                continue
            if row["halt"] and decision>row["halt"].split(" ",1)[1]:
                break
            symbol = ASSETS[a]
            group = files[decision[:7],symbol]
            if not orders[k] or orders[k][0]["decision"]!=decision:
                group.append((k,decision,None))
                missed += 1
                continue
            order = orders[k].popleft()
            check(order["asset"]==symbol and decision<order["entry"]<=order["last_attempt"],"Decision mismatch")
            ticket = int(tickets[d,i,a])
            compare(ticket,order["ticket"])
            compare(p[d,i,a],order["forecast_usdc"])
            compare(min(ticket,ticket*cash/CASH),order["budget"])
            group.append((k,decision,order))
            lock = order["last_attempt"]
            cash += float(order["net"])
        check(not orders[k],"Unexplained trade")
        compare(missed,row["missed"])
        compare(cash-CASH,row["net"])
    details = []
    for (m,a),rows in files.items():
        raw = circle(a,m)
        for k,at,order in rows:
            if order is None:
                i = (int(at[8:10])-1)*1440+minute(at)+PLAN["scenarios"][k[2]][0]
                check(raw[i,7]==0,"Skipped executable order")
                continue
            values = verify(order,raw)
            totals[k].append(values)
            details.append([*k,at,a,order["ticket"],*values])
    summary = []
    for row in summaries:
        k = key(row)
        total = np.sum(np.array(totals[k]).reshape(-1,4),axis=0)
        compare(total[-1],row["net"])
        summary.append([*k,len(totals[k]),*total])
    save_csv(OUT/"costs.csv","arm mode scenario trades gross fees slippage net",summary)
    save_csv(OUT/"costs_by_trade.csv","arm mode scenario decision asset ticket gross fees slippage net",details)
    info = dict(confirmed=len(details),archives=len(files),accounts=len(summaries),
                missed=sum(int(r["missed"]) for r in summaries),result=digest(OUT/"result.json"),
                code=digest(Path(__file__)),verifier=digest(Path("audit79.py")),costs=digest(OUT/"costs.csv"),
                detail=digest(OUT/"costs_by_trade.csv"))
    atomic(OUT/"audit.json",json.dumps(info,indent=2))
    print(info)


if __name__=="__main__":
    main()
