"""Verify the frozen depth cost forecast on the subsequent complete week only."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import json
import numpy as np
from panel43 import (ASSETS, DAY, STEP, digest, stamp, extract, inventory, lower_priority,
                     atomic, save_csv, OUT as PRIOR)
from review43 import compare, independent, compare_file

OUT = Path("reports/block47")
PLAN = json.loads(Path("plan47.json").read_text())


def performance(rows):
    if not rows:
        return [0,None,None,None,None]
    data = np.asarray([r[3:] for r in rows])
    return [len(data),float(data[:,0].mean()),*np.abs(data[:,1:]-data[:,:1]).mean(axis=0)]


def main():
    lower_priority()
    report = json.loads((PRIOR/"summary.json").read_text())
    if any(digest(Path(f))!=sha for f,sha in report["hashes"].items()):
        raise ValueError("Method changed since first block")
    start,end = PLAN["check"]
    warm = PLAN["development"][1]
    if warm not in report["days"] or stamp(warm)+DAY!=stamp(start):
        raise ValueError("Invalid warm-up date")
    completed,jobs = inventory()
    days = [d for d in completed if start<=d<=end]
    if len(days)!=7 or len(set(days))!=7 or stamp(end)-stamp(start)!=6*DAY:
        raise ValueError("The scheduled archive has not completed this week yet")
    OUT.mkdir(exist_ok=True,parents=True)
    x,y = [{k:v for k,v in compare_file(name,report).items() if v["day"]==warm}
           for name in ("features","outcomes")]
    control,rows = {},[]
    tasks = [((day,a),jobs[day,a]) for day in days for a in ASSETS]
    with ProcessPoolExecutor(3,initializer=lower_priority) as pool:
        for batch in pool.map(extract,[[job] for job in tasks]):
            rows.extend(batch)
            if len(rows)%(96*len(ASSETS))==0:
                print(batch[-1][0][0],len(rows),flush=True)
        for value in pool.map(independent,[jobs[d,a] for d in [warm,*days] for a in ASSETS]):
            control.update(value)
    for (d,a,t),p,z in rows:
        if (a,t) in x or not stamp(d)<=t<stamp(d)+DAY or t%STEP:
            raise ValueError("Overlapping observations")
        x[a,t] = dict(state=p[0],cost_bp=p[5])
        y[a,t] = dict(entry_state=z[0],cost60_bp=z[2],gross15_bp=z[3],net15_bp="" if z[4] is None else str(z[4]))
    if len(rows)!=96*len(ASSETS)*7:
        raise ValueError("Missing observations")
    all_pairs,checked = compare(x,y,control)
    test = [r for r in all_pairs if r[1]>=stamp(start)]
    confirmed = checked-sum(t<stamp(start) and v["entry_state"]=="ok" for (a,t),v in y.items())
    errors = [["all",*performance(test)]]
    errors.extend([[a,*performance([r for r in test if r[0]==a])] for a in ASSETS])
    errors.extend([[d,*performance([r for r in test if stamp(d)<=r[1]<stamp(d)+DAY])] for d in days])
    save_csv(OUT/"errors.csv","sample count observed_bp fixed_mae median24h_mae book_mae",errors)
    save_csv(OUT/"matched.csv","asset decision_ms cost60_bp cost15_bp fixed_bp median24h_bp book_bp",test)
    _,n,observed,fixed,median,book = errors[0]
    audit = dict(plan=PLAN,total=len(rows),verified=confirmed,matched=n,lower_error=bool(n and median<min(fixed,book)),
                 files={p:digest(Path(p)) for p in ("plan47.json","panel43.py","review43.py","block47.py","depth35.py")})
    atomic(OUT/"result.json",json.dumps(audit,indent=2))
    print(confirmed,errors[0],audit["lower_error"])


if __name__=="__main__":
    main()
