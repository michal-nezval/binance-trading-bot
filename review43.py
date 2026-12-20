"""Out-of-time cost check, with an independent replay against the original hourly files."""
from collections import defaultdict,deque
from concurrent.futures import ProcessPoolExecutor
import csv
import math
import json
import numpy as np
from panel43 import (OUT,DAY,STEP,DELAY,ASSETS,connection,inventory,target,digest,rates,
                     stamp,lower_priority,atomic,save_csv)
from depth35 import probes


def independent(batch):
    results = {}
    with connection() as c:
        c.execute("set threads=1")
        for job,sha,start,lo,hi in batch:
            p = target(*job,"orderbook",quote="USDC")
            if digest(p)!=sha:
                raise ValueError("Updated book")
            for at,state,_,_,cost,_ in probes(c,p,start):
                if state=="ok":
                    results[job[2],at-DELAY]=cost
    return results


def compare_file(name,reported):
    if digest(OUT/(name+".csv"))!=reported[name]:
        raise ValueError("Changed "+name)
    with (OUT/(name+".csv")).open(encoding="utf-8-sig",newline="") as fp:
        rows = list(csv.DictReader(fp))
    data = {(r["asset"],int(r["t"])):r for r in rows}
    expected = {(a,t) for d in reported["days"] for a in ASSETS for t in range(stamp(d),stamp(d)+DAY,STEP)}
    if len(data)!=len(rows) or set(data)!=expected:
        raise ValueError("Incomplete panel")
    return data


def required(gross_bp,net_bp):
    return 10000*((10000+gross_bp)/(10000+net_bp)-1)


def compare(features,outcomes,control):
    _,_,buy,sell = rates("normal")
    history = defaultdict(deque)
    records = []
    checked = 0
    for (a,t),x in sorted(features.items()):
        y = outcomes[a,t]
        if y["entry_state"]!="ok":
            continue
        fee = float(y["cost60_bp"])
        if (a,t) not in control or not math.isclose(control[a,t],fee,abs_tol=1e-8):
            raise ValueError(f"Mismatch {a} {t}")
        checked+=1
        recent = history[a]
        while recent and recent[0][0]<t-DAY:
            recent.popleft()
        if recent and recent[-1][0]+DELAY>=t:
            raise ValueError("Future baseline")
        if x["state"]=="ok" and y["net15_bp"] and recent:
            # Compare the same set of matched observations under each predictor.
            effective = required(float(y["gross15_bp"]),float(y["net15_bp"]))
            if effective < 0:
                raise ValueError("Crossed price")
            records.append([a,t,fee,effective,1e4*(buy/sell-1),np.median([v for _,v in recent]),
                            float(x["cost_bp"])])
        recent.append((t,fee))
    return records,checked


def main():
    lower_priority()
    report = json.loads((OUT/"summary.json").read_text())
    x,y = [compare_file(k,report) for k in ("features","outcomes")]
    _,jobs = inventory()
    control = {}
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        for result in pool.map(independent,[batch for (d,a),batch in jobs.items() if d in report["days"]]):
            control.update(result)
    records,checked = compare(x,y,control)
    errors = []
    for asset in ("all",*ASSETS):
        sample = np.array([r[2:] for r in records if asset=="all" or asset==r[0]])
        if not len(sample):
            continue
        for i,k in enumerate(("same_time","15min")):
            target_cost = sample[:,i]
            errors.append([asset,k,len(sample),float(target_cost.mean()),
                           *np.abs(sample[:,2:]-target_cost[:,None]).mean(axis=0)])
    save_csv(OUT/"errors.csv","asset horizon count observed_bp fixed_mae median24h_mae book_mae",errors)
    audit = dict(confirmed=checked,matched=len(records),source=digest(OUT/"summary.json"))
    atomic(OUT/"audit.json",json.dumps(audit,indent=2))
    print(audit,errors[:2])


if __name__=="__main__":
    main()
