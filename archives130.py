"""Fetch only required public, checksummed Binance spot history for the frozen clocks."""
import json
from concurrent.futures import ThreadPoolExecutor
import history130 as h
from history130 import m,ROOT,src


def run():
    tasks=h.jobs(h.read())
    m.check(len(tasks)==136 and src.CAP==2_000_000_000,"Unexpected download scope")
    print("Missing",sum(not src.path(*k).exists() for k in tasks),flush=True)
    records=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        for record in pool.map(src.fetch,tasks):
            records.append(record)
            if len(records)%25==0:
                print(len(records),flush=True)
    f=ROOT/"archives.csv"
    m.save_csv(f,"day asset digest bytes path",records)
    info=dict(code=m.digest(m.BASE/"archives130.py"),source=m.digest(ROOT/"signals.json"),
        files=len(records),size=sum(r[3] for r in records),sha=m.digest(f))
    m.atomic(ROOT/"archives.json",json.dumps(info,indent=2))
    print(info["files"],info["size"])


if __name__=="__main__":
    m.lower_priority()
    run()
