"""Reconcile total and supplemental P&L. Compare selectors by USDT spent and by day."""
from collections import defaultdict
import csv
import math
import numpy as np

from december_check import BOUNDARY,END as DEC_END
from engine import CAPITAL
from exit_sensitivity import resample
from midnight_choice import OUT,RULES
from regime_test import START,END,FIRST,SPLIT,LAST
from report import save_csv
from rsi_2021 import BEGIN
from spot_archive import DAY,months
from weekly_session import attribution

PERIODS={"full":(FIRST,LAST),"recent":(SPLIT,LAST),"2021":(BEGIN,FIRST),"december":(BOUNDARY,DEC_END)}


def read(name):
    with (OUT/(name+".csv")).open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            yield (r["period"],r["market"],r["rule"]),r


def check(summary,ledger):
    period=summary["period"]
    left,right=PERIODS[period]
    log=[]
    by_day=defaultdict(list)
    for r in ledger:
        if not (r["day"]==r["entry"][:10]==r["sale"][:10] and r["entry"]<=r["sale"]
                and float(r["unsold"])==0):
            raise ValueError("Invalid intraday execution")
        row=[r["day"],int(r["extra"]),r["pair"],r["entry"],r["sale"],float(r["paid"]),
             r["reason"],0.,float(r["pnl"])]
        log.append(row)
        by_day[r["day"]].append(row)
    cash=CAPITAL
    change=1.
    result={}
    for d,rows in sorted(by_day.items()):
        extra=[r for r in rows if r[1] and r[5]]
        if extra:
            paid=math.fsum(r[5] for r in extra)
            pnl=math.fsum(r[-1] for r in extra)
            primary=[r for r in rows if not r[1] and r[5]]
            if (len({r[2] for r in extra})!=len(extra) or paid>cash*.0125+1e-7
                    or primary and min(r[3] for r in primary)<=max(r[4] for r in extra)):
                raise ValueError("Overlapping trades or budget exceeded")
            change*=1+pnl/cash
            result[d]=(paid,pnl)
        cash+=math.fsum(r[-1] for r in rows)
    weeks=list(attribution(log,left,right))
    paid,pnl=np.array(list(result.values())).sum(0)
    metrics=dict(net=cash/CAPITAL-1,extra_net=change-1,weeks=len(weeks),wins=sum(r[6]>0 for r in weeks),
                 days=len(result),winning_days=sum(x[1]>0 for x in result.values()),paid=paid,pnl=pnl,
                 per100=100*pnl/paid,worst_usdt=min(x[1] for x in result.values()))
    if summary["cagr"]:
        metrics["cagr"]=(cash/CAPITAL)**(365.2425*DAY/(right-left))-1
    for key,value in metrics.items():
        if not math.isclose(value,float(summary[key]),abs_tol=1e-8):
            raise ValueError("Changed ledger "+key)
    return result


def per100(table):
    paid,pnl=np.array(list(table.values())).sum(0)
    return 100*pnl/paid


def compare(original,current):
    shared=sorted(original.keys()&current.keys())
    def rate(table,d):
        x,y=table[d]
        return 100*y/x
    gains=sorted(((rate(current,d)-rate(original,d),d) for d in shared),reverse=True)
    removed={d for x,d in gains[:3] if x>1e-10}
    def remaining(table):
        return per100({d:table[d] for d in shared if d not in removed})
    return [len(shared),len(original.keys()^current.keys()),sum(x>1e-10 for x,_ in gains),
            sum(x< -1e-10 for x,_ in gains),per100(current)-per100(original),
            remaining(current)-remaining(original) if len(shared)>len(removed) else None,
            " ".join(sorted(removed))]


def sampled(table,calendar,idx):
    # Keep both the cash used and the net result for every sampled month.
    flows=np.zeros((len(calendar),2))
    for d,amounts in table.items():
        flows[calendar.index(d[:7])]+=amounts
    paid,pnl=flows[idx].sum(1).T
    if not (paid>0).all():
        raise ValueError("No investments in sample")
    return 100*pnl/paid


def run():
    history=defaultdict(list)
    for k,r in read("trades"):
        history[k].append(r)
    results={}
    for k,r in read("summary"):
        if k in results:
            raise ValueError("Repeated summary")
        results[k]=check(r,history[k])
    expected={(p,m,r) for p in PERIODS for m in ("normal","thin") for r in RULES}
    if history.keys()!=expected or results.keys()!=expected:
        raise ValueError("Missing or unexpected scenario")
    calendar=list(months(START,END))
    idx=resample(len(calendar))
    rows=[]
    for m in ("normal","thin"):
        reference=sampled(results["full",m,"original"],calendar,idx)
        for p in PERIODS:
            base=results[p,m,"original"]
            for rule in RULES:
                data=results[p,m,rule]
                checks=[None]*4
                if p=="full":
                    draws=sampled(data,calendar,idx)
                    checks=[*np.quantile(draws,[.05,.95]),*np.quantile(draws-reference,[.05,.95])]
                rows.append([p,m,rule,*compare(base,data),*checks])
    save_csv(OUT/"audit.csv","period market rule common unmatched better worse delta ex3 removed "
             "low high delta_low delta_high",rows)
    print("Verified",len(results),"ledgers",sum(map(len,history.values())),"rows")


if __name__=="__main__":
    run()
