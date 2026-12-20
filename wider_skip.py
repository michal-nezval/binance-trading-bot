"""Does the warning avoid worse evening entries than random, month-matched omissions?"""
from collections import defaultdict
import csv
import math
import numpy as np

from report import save_csv
from wider_reversal import OUT


def random_omissions(gains,skipped,*,count=10000,seed=178,strata=None):
    """Keep actual position sizes fixed. Sample equal counts per month without replacement."""
    if not skipped<=gains.keys() or not skipped or count<=0:
        raise ValueError("Invalid omission set")
    months=defaultdict(list)
    for day in sorted(gains):
        months[day[:7],strata[day] if strata is not None else ""].append(day)
    rng=np.random.default_rng(seed)
    draws=np.zeros(count)
    for dates in months.values():
        n=sum(day in skipped for day in dates)
        if not n:
            continue
        avoided=-np.log1p([gains[d] for d in dates])
        selected=np.argpartition(rng.random((count,len(dates))),n-1,axis=1)[:,:n]
        draws+=avoided[selected].sum(1)
    actual=-math.fsum(math.log1p(gains[d]) for d in skipped)
    return [len(skipped),math.expm1(actual),*np.expm1(np.quantile(draws,[.05,.5,.95])),
            float(np.mean(draws>=actual-1e-14))]


def run():
    with (OUT/"days.csv").open(encoding="utf-8") as file:
        rows=list(csv.DictReader(file))
    with (OUT/"trades.csv").open(encoding="utf-8") as file:
        pairs={(r["market"],r["day"]):r["pair"] for r in csv.DictReader(file)
               if r["rule"]=="original" and r["kind"]=="extra"}
    result=[]
    for mode in ("normal","thin"):
        for label,start in (("full","2022"),("recent","2025")):
            data={rule:{r["day"]:float(r["gain"]) for r in rows if r["rule"]==rule and
                   r["kind"]=="extra" and r["market"]==mode and int(r["count"]) and r["day"]>=start}
                  for rule in ("original","skip")}
            gains=data["original"]
            removed=gains.keys()-data["skip"].keys()
            for group in ("month","month_pair"):
                strata={day:pairs[mode,day] for day in gains} if group=="month_pair" else None
                test=random_omissions(gains,removed,strata=strata)
                print(mode,label,group,*test)
                result.append([mode,label,group,*test])
    save_csv(OUT/"omissions.csv","market period group omitted actual random_p05 random_median random_p95 "
             "fraction_random_at_least_as_good",result)


if __name__=="__main__":
    run()
