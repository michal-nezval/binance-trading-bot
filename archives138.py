"""Acquire public Binance USDC trades for just the earlier selected day/asset pairs."""
import json
from concurrent.futures import ThreadPoolExecutor
import extended138 as b
from extended138 import ROOT,m,src


def run():
    tasks=b.jobs(b.read())
    m.check(len(tasks)<=4*len(b.OLD) and src.CAP==2_000_000_000,"Unexpected budget")
    print(len(tasks),"needed,",sum(not src.path(*k).exists() for k in tasks),"missing",flush=True)
    records=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for record in pool.map(src.fetch,tasks):
            records.append(record)
            if len(records)%50==0:
                print(len(records),flush=True)
    f=ROOT/"archives.csv"
    m.save_csv(f,"day asset digest bytes path",records)
    info=dict(code=m.digest(m.BASE/"archives138.py"),source=m.digest(ROOT/"signals.json"),
        files=len(records),size=sum(r[3] for r in records),sha=m.digest(f))
    m.atomic(ROOT/"archives.json",json.dumps(info,indent=2))
    print(info["files"],info["size"])


if __name__=="__main__":
    m.lower_priority()
    run()
