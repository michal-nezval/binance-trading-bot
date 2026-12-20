"""Separate never-forwarded historical execution outcomes at a fixed budget."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import numpy as np
from bench80 import (ASSETS,PLAN,DATES,LAST,DAY,END,months,stamp,utc,check,digest,atomic,lower_priority,
                     read,verify,load,execute,minute,compare)
from intraday40 import CACHE as SOURCE

OUT = Path("reports/universe88")
SPEC = json.loads(Path("plan88.json").read_text())
CACHE = Path("data/universe88")
SCENARIOS = tuple(PLAN["scenarios"])
TICKETS = SPEC["tickets"]


def build(m):
    lower_priority()
    with load(verify(),"USDC",m) as data:
        panel = data["day"]
    shape = len(panel),LAST,len(ASSETS),len(TICKETS),len(SCENARIOS)
    net = np.zeros(shape)
    last = np.full(shape,-1,np.int16)
    residual = np.zeros(shape,bool)
    for d,day in enumerate(panel):
        for i in range(LAST):
            for a in range(len(ASSETS)):
                for j,ticket in enumerate(TICKETS):
                    for k,s in enumerate(SCENARIOS):
                        result = execute(day,a,i,ticket,s)
                        if result is None:
                            continue
                        key = d,i,a,j,k
                        last[key],residual[key],net[key] = result[1],result[5]>0,result[7]
    return net,last,residual


def confirm(net):
    root = Path("reports/assets83")
    check(digest(root/"matched.csv")==json.loads((root/"result.json").read_text())["files"]["matched.csv"],
          "Changed comparison")
    n = 0
    for r in read("matched.csv",root):
        if r["sample"]=="proposals" and r["arm"]=="single":
            d = (stamp(r["decision"][:10])-int(DATES[0]))//DAY
            i = minute(r["decision"])//15
            for a,asset in enumerate(ASSETS):
                compare(net[d,i,a,0,SCENARIOS.index(r["scenario"])],r[asset])
                n += 1
    check(n==425*len(ASSETS)*len(SCENARIOS),"Wrong counts")
    return n


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    CACHE.mkdir(exist_ok=True,parents=True)
    keys = list(months(PLAN["history"][:7],END))
    with ProcessPoolExecutor(max_workers=3) as pool:
        data = []
        for m,block in zip(keys,pool.map(build,keys),strict=True):
            data.append(block)
            if m.endswith(("06","12","11")):
                print(m,flush=True)
    net,last,residual = [np.concatenate(part)[1:] for part in zip(*data)]
    t = np.arange(stamp(PLAN["history"])+DAY,stamp(PLAN["end_exclusive"]),DAY)
    check(len(net)==len(t) and np.isfinite(net).all(),"Missing outcomes")
    np.testing.assert_array_equal(t[-len(DATES):],DATES)
    n = confirm(net[-len(DATES):])
    path = CACHE/"outcomes.npz"
    np.savez_compressed(path,t=t,net=net,last=last,residual=residual)
    code = ("universe88.py","plan88.json","stop79.py","plan40.json",str(SOURCE/"manifest.json"))
    atomic(OUT/"data.json",json.dumps(dict(spec=SPEC,proposals=int(np.prod(net.shape[:3])),evaluations=net.size,
           confirmed=n,assets=ASSETS,scenarios=SCENARIOS,sha=digest(path),
           sources={p:digest(Path(p)) for p in code}),indent=2))
    print(n,net.shape,flush=True)


if __name__=="__main__":
    main()
