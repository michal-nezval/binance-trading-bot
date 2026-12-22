"""Fetch only missing public market files for the fixed selection. No account access."""
from concurrent.futures import ThreadPoolExecutor
import json
from signals143 import src,ROOT,read,requests,m,WINDOWS


def run():
    events,_=read()
    tasks=requests(events)
    m.check(len(tasks)<=908 and src.CAP==2_000_000_000 and all(d in WINDOWS["old_usdc"]
            and k in m.ASSETS for d,k in tasks),"Unexpected requests")
    print(len(tasks),"needed",sum(not src.path(*k).exists() for k in tasks),"missing",flush=True)
    records=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for record in pool.map(src.fetch,tasks):
            records.append(record)
            if len(records)%25==0:
                print(len(records),flush=True)
    file=ROOT/"archives.csv"
    m.save_csv(file,"day asset digest bytes path",records)
    info=dict(code=m.digest(m.BASE/"archives143.py"),source=m.digest(ROOT/"signals.json"),
        files=len(records),size=sum(r[3] for r in records),sha=m.digest(file))
    m.atomic(ROOT/"archives.json",json.dumps(info,indent=2))
    print(info["files"],info["size"])


if __name__=="__main__":
    m.lower_priority()
    run()
