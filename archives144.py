"""Fetch only missing public market files for the fixed selection. No account access."""
from concurrent.futures import ThreadPoolExecutor
import json
from stream144 import ROOT,read,jobs,m,WINDOWS
from archives122 import fetch,CAP,path


def run():
    events,_=read()
    tasks=jobs(events)
    m.check(len(tasks)<=454*8 and CAP==2_000_000_000 and all(d in WINDOWS["old_usdc"]
            and k in m.ASSETS for d,k in tasks),"Unexpected requests")
    print(len(tasks),"needed",sum(not path(*k).exists() for k in tasks),"missing",flush=True)
    records=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for record in pool.map(fetch,tasks):
            records.append(record)
            if len(records)%25==0:
                print(len(records),flush=True)
    file=ROOT/"archives.csv"
    m.save_csv(file,"day asset digest bytes path",records)
    info=dict(code=m.digest(m.BASE/"archives144.py"),source=m.digest(ROOT/"signals.json"),
        files=len(records),size=sum(r[3] for r in records),sha=m.digest(file))
    m.atomic(ROOT/"archives.json",json.dumps(info,indent=2))
    print(info["files"],info["size"])


if __name__=="__main__":
    m.lower_priority()
    run()
