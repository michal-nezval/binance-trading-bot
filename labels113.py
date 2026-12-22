"""Extract only fixed-horizon counterfactuals from audited, already packed outcomes."""
import csv
import json
import numpy as np
import direction98 as d
from direction98 import a,m,o

ROOT=m.BASE/"reports/waves113"
SPEC=json.loads((m.BASE/"plan113.json").read_text())
SLOTS=SPEC["hold"]//o.f.STEP
K=o.N-SLOTS+1
LIMIT=SPEC["threshold"]*o.f.TICKET


def extract(row):
    i=np.arange(K)
    idx=o.position(i,i+SLOTS)
    sc=o.SCENARIOS.index("normal")
    net=row["net"][sc,idx]
    finish=row["finish"][sc,idx]
    m.check(np.array_equal(np.isnan(net),finish==o.MISSING) and not np.isinf(net).any(),
            "Invalid fill mask")
    return np.where(finish==o.MISSING,0.,net)


def run():
    ready=a.verified()
    m.check(a.ready94.labels()==len(a.DAYS)*d.W*o.N and SLOTS==48 and K==235,"Clock mismatch")
    ROOT.mkdir(exist_ok=True,parents=True)
    with (o.OUT/"ledger.csv").open(newline="") as src:
        ledger={(r["day"],r["asset"]):r for r in csv.DictReader(src)}
    y=np.empty((len(a.DAYS),K,d.W))
    for j,day in enumerate(a.DAYS):
        for k,asset in enumerate(m.ASSETS):
            y[j,:,k]=extract(o.read(day,asset,ledger[day,asset]))
        if j%100==0:
            print(day,flush=True)
    sha=d.train95.save(ROOT/"net.npz",days=a.DAYS,assets=m.ASSETS,net=y)
    m.atomic(ROOT/"labels.json",json.dumps(dict(ready=ready,net=sha,
             script=m.digest(m.BASE/"labels113.py"),plan=m.digest(m.BASE/"plan113.json"))))


if __name__=="__main__":
    m.lower_priority()
    run()
