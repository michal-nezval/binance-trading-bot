"""Paired calendar-block sensitivity for exits. Descriptive only, after model selection."""
import csv
import math
import numpy as np
from exits import BASKETS, DAYS, OUT, START, END, MARKETS, POLICIES
from spot_archive import months
from report import save_csv


def resample(n, seed=7281, count=10000, span=3):
    rng=np.random.default_rng(seed)
    starts=rng.integers(0,n,size=(count,math.ceil(n/span)))
    return ((starts[:,:,None]+np.arange(span))%n).reshape(count,-1)[:,:n]


def sensitivity(reference,policy,idx,*,start=START,end=END,days=DAYS):
    if reference.keys()!=policy.keys():
        raise ValueError("Mismatched calendar")
    calendar=list(months(start,end))
    if days<=0 or idx.shape[1]!=len(calendar):
        raise ValueError("Invalid calendar length")
    log_months=np.zeros((len(calendar),2))
    changes=[]
    for date in reference:
        a,b=math.log1p(reference[date]),math.log1p(policy[date])
        log_months[calendar.index(date[:7])] += a,b
        changes.append((b-a,date))
    sampled=np.expm1(log_months[idx].sum(1)*(365.2425/days))
    delta=sampled[:,1]-sampled[:,0]
    # Remove the days that most favoured switching. Same dates on both sides.
    removed={d for x,d in sorted(changes,reverse=True)[:3] if x>0}
    def rate(series):
        return math.expm1(math.fsum(math.log1p(x) for d,x in series.items() if d not in removed)
                          *(365.2425/days))
    diff=np.diff(np.expm1(log_months.sum(0)*(365.2425/days)))[0]
    return [diff,*np.quantile(delta,[.05,.95]),rate(policy)-rate(reference),
            *np.quantile(sampled[:,1],[.05,.95])," ".join(sorted(removed))]


def build(panels=BASKETS):
    idx=resample(len(list(months(START,END))))
    result=[]
    for panel in panels:
        matched={}
        with (OUT/panel/"matched.csv").open(encoding="utf-8") as file:
            for r in csv.DictReader(file):
                matched.setdefault((r["market"],r["exit"]),{})[r["day_utc"]]=float(r["return"])
        for market in MARKETS:
            ref=matched[market.label,"time"]
            for policy in POLICIES:
                s=sensitivity(ref,matched[market.label,policy.name],idx)
                result.append([panel,market.label,policy.name,*s])
                if policy.name=="day":
                    print(panel,market.label,*(f"{x:+.2%}" for x in s[:-1]),s[-1])
    save_csv(OUT/"sensitivity.csv",
             "basket market exit cagr_difference difference_p05 difference_p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             result)


if __name__=="__main__":
    build()
