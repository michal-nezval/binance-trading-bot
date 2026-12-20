"""Reconcile evening sales and distinguish forecast quality from changes in exit frequency."""
import csv
import math
from collections import defaultdict

import numpy as np

from adaptive_target import FIXED,OUT,TIMING,threshold
from daily_shock import quarantined
from engine import Costs
from exits import MARKETS
from market import stamp
from report import save_csv


def shuffle(net,chosen,dates,count=10000):
    """Reassign observed targets within each month, without changing their frequencies."""
    rng=np.random.default_rng(74691)
    sample=np.zeros(count)
    for m in sorted(set(d[:7] for d in dates)):
        days=np.array([i for i,d in enumerate(dates) if d.startswith(m)])
        assignments=np.broadcast_to(chosen[days],(count,len(days)))
        sample+=net[days,rng.permuted(assignments,axis=1)].sum(axis=1)
    return sample


def check(rows,original,costs):
    pairs=defaultdict(dict)
    for r in rows:
        day,key=r["day"],r["bp"]
        if key in pairs[day]:
            raise ValueError("Duplicate day and exit")
        pairs[day][key]=r
    if pairs.keys()!=original.keys():
        raise ValueError("Different entry days")
    for day,by_key in sorted(pairs.items()):
        if by_key.keys()!=FIXED.keys():
            raise ValueError("Missing exit")
        base=original[day]
        r=by_key["60"]
        if (r["reason"]!=base["reason"] or r["last_minute"]!=base["last_minute"]
                or not math.isclose(float(r["net"]),float(base["net"]),abs_tol=1e-8)):
            raise ValueError("Original sale changed")
        chosen=threshold(float(r["volatility"]))
        for key,v in by_key.items():
            paid,net,gross=map(float,(v["paid"],v["net"],v["gross"]))
            if (not 0<paid<=125+1e-8 or v["pair"]!=base["pair"] or v["paid"]!=base["paid"]
                    or v["volatility"]!=r["volatility"] or int(v["adaptive"])!=int(FIXED[key]==chosen)
                    or not math.isclose((paid/costs.buy+gross)*costs.sell-paid,net,abs_tol=1e-8)):
                raise ValueError("Invalid matched sale")
        yield day,[by_key[key] for key in FIXED]


def analyze(mode,verified,period):
    costs=Costs(slip=mode.slip)
    days,groups=zip(*verified)
    def values(k):
        return np.array([[float(r[k]) for r in group] for group in groups])
    net=values("net")
    gross=values("gross")
    paid=values("paid")[:,0]
    chosen=np.argmax(values("adaptive"),axis=1)
    sample=shuffle(net,chosen,days)
    ids=np.arange(len(days))
    for key in [*FIXED,"adaptive","hindsight"]:
        if key=="adaptive":
            j=chosen
        elif key=="hindsight":
            j=np.argmax(net,axis=1)
        else:
            j=list(FIXED).index(key)
        gains=net[ids,j]
        raw=gross[ids,j]
        # Keep identical quantities and fill prices. Strip fees only.
        fee=costs.fee*(paid/(1+costs.fee)+(paid+gains)/(1-costs.fee))
        slip=raw-gains-fee
        if np.any(slip<0):
            raise ValueError("Negative slippage")
        yield [mode.label,period,key,len(days),int((gains>0).sum()),raw.sum(),slip.sum(),
               fee.sum(),gains.sum(),int((gains>net[ids,1]+1e-8).sum()),
               int((gains<net[ids,1]-1e-8).sum()),*np.quantile(sample,[.05,.5,.95]),
               float(np.mean(sample<gains.sum()))]


def run():
    def read(path):
        with path.open(encoding="utf-8") as file:
            return list(csv.DictReader(file))
    rows=read(OUT/"matched.csv")
    refs=read(TIMING/"matched.csv")
    skip=quarantined()
    summary=[]
    for mode in MARKETS[:2]:
        original={r["day"]:r for r in refs if r["market"]==mode.label
                  and r["rule"]=="original" and float(r["paid"])>0}
        matched=list(check([r for r in rows if r["market"]==mode.label],original,Costs(slip=mode.slip)))
        for period,subset in [("full",matched),("clean",[r for r in matched if stamp(r[0]) not in skip]),
                              ("recent",[r for r in matched if r[0]>="2025-01-01"])]:
            for row in analyze(mode,subset,period):
                summary.append(row)
                if row[2] in ("45","60","adaptive","hindsight"):
                    print(*[round(v,3) if isinstance(v,float) else v for v in row])
    save_csv(OUT/"audit.csv","market period rule buys wins gross slip fees net better worse "
             "random05 random50 random95 beats_random",summary)


if __name__=="__main__":
    run()
