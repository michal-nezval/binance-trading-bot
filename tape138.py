"""Validate every old transaction against its minute and prepare cumulative liquidity."""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import shutil
import old122
import tape95 as tape
import extended138 as h
from extended138 import m,a,ROOT

CACHE=m.BASE/"data/tape138"
CAP=3_000_000_000


def version():
    return dict(h.version(),**{k:m.digest(m.BASE/k) for k in ("archives138.py","tape138.py","old122.py",
        "tape95.py","reports/extended138/signals.json","reports/extended138/archives.json")})


def path(day,asset):
    m.check(day in h.OLD and asset in m.ASSETS,"Bad clock")
    return CACHE/(day+"-"+asset+".npz")


def build(row,sha):
    day,asset=row["day"],row["asset"]
    file=path(day,asset)
    marker=file.with_suffix(".json")
    ref=sha[h.h.archive.usdc28.name(asset,day[:7])]
    meta=[row["digest"],ref]
    if file.exists() and marker.exists():
        saved=a.ready94.load(marker)
        if saved["code"]==version() and saved["record"][:2]==meta and m.digest(file)==saved["record"][3]:
            return file.name,saved["record"]
    key,book=old122.load(row,sha)
    n=len(book.buy.times)+len(book.sell.times)
    tape.save(file,book,*meta,day,asset)
    record=[*meta,n,m.digest(file)]
    tape.read(file,day,asset,record)
    m.atomic(marker,json.dumps(dict(code=version(),record=record)))
    return file.name,record


def run():
    code=version()
    info=a.ready94.load(ROOT/"archives.json")
    file=ROOT/"archives.csv"
    m.check(info["code"]==code["archives138.py"] and info["source"]==code["reports/extended138/signals.json"]
            and info["sha"]==m.digest(file),"Different download")
    with file.open(newline="") as stream:
        rows=list(csv.DictReader(stream))
    m.check([(r["day"],r["asset"]) for r in rows]==h.jobs(h.read()),"Missing tape")
    sha=a.ready94.load(h.h.archive.ROOT/"signals.json")["archives"]
    count=sum(int(m.candles(r["day"],r["asset"])[0][:,6].sum()) for r in rows)
    estimate=count*24+len(rows)*20000
    print(count,estimate,flush=True)
    m.check(estimate<=CAP and shutil.disk_usage(m.BASE).free>estimate+40_000_000_000,"Insufficient cache budget")
    CACHE.mkdir(exist_ok=True,parents=True)
    records={}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for name,value in pool.map(lambda row:build(row,sha),rows):
            records[name]=value
            if len(records)%20==0:
                print(len(records),flush=True)
    m.check(count==sum(r[2] for r in records.values()) and version()==code,"Incomplete replay")
    m.atomic(ROOT/"tapes.json",json.dumps(dict(code=code,files=records,trades=count),indent=2))
    print("Verified",len(records),count,flush=True)


def manifest():
    info=a.ready94.load(ROOT/"tapes.json")
    m.check(info["code"]==version() and set(info["files"])=={path(*k).name for k in h.jobs(h.read())},
            "Incomplete archive")
    return info["files"]


if __name__=="__main__":
    m.lower_priority()
    run()
