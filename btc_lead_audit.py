"""Pair every comparison by decision timestamp and keep unfilled choices in the cash totals."""
import csv
import math
import statistics
from collections import defaultdict
from datetime import datetime

from btc_lead import OUT,MODES,HOLD,LEVELS
from daily_policy import SYMBOLS,EVENING_WEIGHT
from engine import CAPITAL,Costs
from market import utc
from regime_test import SPLIT
from report import save_csv

EXEC={m.label:m for m in MODES}


def audit(row):
    start=datetime.fromisoformat(row["decision_utc"])
    minute=start.hour*60+start.minute
    mode=EXEC[row["market"]]
    h=int(row["hold"])
    delay=int(row["delay"])
    last=int(row["sale_offset"])
    amount,paid,net,left=(float(row[k]) for k in ("proceeds","paid","pnl","residual"))
    if not (65<=minute<=1170 and delay==mode.delay and h in HOLD and
            delay<=last and minute+last<1440 and 0<=paid<=CAPITAL*EVENING_WEIGHT+1e-8 and
            0<=amount<math.inf and math.isclose(net,amount-paid,abs_tol=1e-8) and left>=0):
        raise ValueError("Invalid execution or ledger")
    if (row["reason"] not in ("skip","stop","time") or (paid==0)!=(row["reason"]=="skip")
            or (not paid and amount) or (row["reason"]=="time" and last<h+delay)):
        raise ValueError("Invalid sale")
    cost=Costs(slip=mode.slip)
    gross=amount/cost.sell-paid/cost.buy
    return paid,net,gross,left


def pair(rows):
    groups=defaultdict(dict)
    for r in rows:
        key=r["rule"],float(r["threshold"]),r["market"],int(r["hold"]),r["decision_utc"][:10]
        rank=int(r["rank"])
        if rank in groups[key] or key[0] not in ("price","flow") or key[1] not in LEVELS:
            raise ValueError("Invalid rule or repeated daily choice")
        groups[key][rank]=(r["decision_utc"],r["asset"],audit(r))
    for key,batch in groups.items():
        if (set(batch)!={1,2,3,4} or len({r[0] for r in batch.values()})!=1 or
                {r[1] for r in batch.values()}!=set(SYMBOLS)):
            raise ValueError("Unmatched spot peers")
        yield key,[batch[i][2] for i in range(1,5)]


def summarize(series,choice):
    selected=[s[choice] for s in series]
    filled=[x for x in selected if x[0]>0]
    returns=[x[1]/x[0] for x in filled]
    matched=[s for s in series if all(x[0]>0 and x[3]<1e-10 for x in s)]
    relative=[]
    for s in matched:
        moves=[x[1]/x[0] for x in s]
        pick=moves.pop(choice)
        relative.append(pick-statistics.mean(moves))
    cash=math.fsum(x[1] for x in filled)
    gross=math.fsum(x[2] for x in filled)
    return [len(series),len(filled),sum(x>0 for x in returns),sum(x[3]>=1e-10 for x in filled),
            statistics.mean(returns) if filled else None,gross,gross-cash,cash,
            math.fsum(sorted(x[1] for x in filled)[:-3]),len(matched),
            statistics.mean(relative) if relative else None]


def run(folder=OUT):
    cases=defaultdict(list)
    with (folder/"trades.csv").open(encoding="utf-8") as file:
        for (rule,level,market,h,day),values in pair(csv.DictReader(file)):
            for period in ("full","recent" if day>=utc(SPLIT)[:10] else "early"):
                cases[rule,level,market,h,period].append(values)
    results=[]
    for key,series in sorted(cases.items()):
        for index,label in ((0,"laggard"),(3,"leader")):
            stats=summarize(series,index)
            results.append([*key,label,*stats])
            if key[2]=="normal" and key[4]=="full" and index==0:
                print(key[0],key[1],key[3],stats[1],stats[2],f"{stats[4]:+.3%}",round(stats[7],2),
                      f"{stats[-1]:+.3%}")
    save_csv(folder/"summary.csv","rule threshold market hold period choice signals filled wins unfinished "
             "mean_net gross costs pnl pnl_ex3 matched difference_vs_peers",results)


if __name__=="__main__":
    run()
    if (OUT/"fall"/"trades.csv").exists():
        run(OUT/"fall")
