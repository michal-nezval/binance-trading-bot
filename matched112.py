"""Equal-frequency and same-day shadow comparisons, one independent 125 ticket per signal."""
from collections import defaultdict
import csv
import json
import numpy as np
from pressure112 import m,a,o,TEST,ROOT,load
from simulate112 import version


def compare(samples):
    rng=np.random.default_rng(112)
    trials=10000
    totals=np.zeros(trials)
    chosen=same_time=same_day=n=changed=0
    for month in sorted(samples):
        values=samples[month]
        spot=np.array([v[0] for v in values])
        present=[v for v in values if v[1] is not None]
        count=len(present)
        if not count:
            continue
        n+=count
        chosen+=sum(v[1] for v in present)
        same_day+=sum(v[0] for v in present)
        changed+=sum(v[2] for v in present)
        same_time+=sum(v[1] for v in present if not v[2])
        # Each draw selects the same number of distinct first spot days in this month.
        order=np.argsort(rng.random((trials,len(spot))),axis=1)[:,:count]
        totals+=spot[order].sum(axis=1)
    m.check(n>0,"No matched days")
    return dict(n=n,net=chosen,mean=chosen/n,earlier_spot_same_days=same_day,different_clock=changed,
                same_clock_net=same_time,random_mean=float(totals.mean()),
                random_interval=np.quantile(totals,[.025,.975]).tolist(),
                random_at_least_as_high=float(np.mean(totals>=chosen)),draws=trials)


def run():
    report=a.ready94.load(ROOT/"result.json")
    m.check(report["inputs"]==version(),"Changed source")
    a.ready94.labels()
    signals=load()
    with (o.OUT/"ledger.csv").open(newline="") as src:
        ledger={row["day"]:row for row in csv.DictReader(src) if row["asset"]=="BTC"}
    samples={sc:defaultdict(list) for sc in o.SCENARIOS}
    for day in TEST:
        choices=signals[day]
        if not choices:
            continue
        market=o.read(day,"BTC",ledger[day])
        for sc_index,sc in enumerate(o.SCENARIOS):
            def result(t):
                i=np.array([t//5])
                j=o.position(i,i+48)[0]
                finish=int(market["finish"][sc_index,j])
                net=float(market["net"][sc_index,j])
                m.check(finish!=o.RESIDUAL and np.isnan(net)==(finish==o.MISSING),"Invalid reference")
                return 0. if finish==o.MISSING else net
            at=choices.get("opposing")
            spot=choices["spot"]
            m.check(at is None or at>=spot,"Unmatched control")
            samples[sc][day[:7]].append((result(spot),None if at is None else result(at),at!=spot))
    summary={sc:compare(rows) for sc,rows in samples.items()}
    out=dict(inputs=m.digest(ROOT/"result.json"),review=m.digest(m.BASE/"matched112.py"),
             ledger=m.digest(o.OUT/"ledger.csv"),summary=summary)
    m.atomic(ROOT/"matched.json",json.dumps(out,indent=2,allow_nan=False))
    print(summary)


if __name__=="__main__":
    m.lower_priority()
    run()
