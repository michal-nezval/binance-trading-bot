"""Acquire just the missing verified USDC event archives for the old period."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import shutil
import time
from threading import Lock
from zipfile import ZipFile
import shocks103 as s
from shocks103 import m,a
from history24_source import public,write,FLOOR,MAX


ROOT=m.BASE/"data/shocks104"
OUT=m.BASE/"reports/shocks104"
CAP=3_000_000_000
LOCK=Lock()


def jobs():
    events=s.load()["old_usdc"]
    tasks=[(day,item["signal"]["asset"]) for day,item in events.items() if item["signal"]]
    m.check(len(tasks)==35 and all("2024-04-01"<=d<"2025-06-29" and k in m.ASSETS for d,k in tasks),
            "Unexpected archive request")
    return tasks


def path(day,asset):
    name=f"{asset}USDC-trades-{day}.zip"
    prior=m.BASE/"data/flow25-archives"/name
    if prior.is_file() and prior.with_suffix(".zip.CHECKSUM").is_file():
        return prior
    return ROOT/name


def request(url,limit):
    for i in range(3):
        try:
            return public(url,limit)
        except OSError as exc:
            if i>=2 or getattr(exc,"code",None) in (403,404,429):
                raise
            time.sleep(2**i)


def get(job):
    day,asset=job
    dst=path(day,asset)
    url=f"https://data.binance.vision/data/spot/daily/trades/{asset}USDC/{dst.name}"
    sig=dst.with_suffix(".zip.CHECKSUM")
    text=sig.read_bytes() if sig.exists() else request(url+".CHECKSUM",1024)
    digest,name=text.decode("ascii").split()
    m.check(name.lstrip("*")==dst.name and len(digest)==64,"Incorrect checksum name")
    if not dst.exists():
        data=request(url,MAX)
        m.check(sha256(data).hexdigest()==digest,"Bad archive checksum")
        with LOCK:
            size=sum(p.stat().st_size for p in ROOT.iterdir() if p.is_file())
            m.check(size+len(data)+65536<=CAP and shutil.disk_usage(ROOT).free>FLOOR+len(data),
                    "Archive limit")
            write(dst,data)
    m.check(m.digest(dst)==digest,"Changed archive")
    with ZipFile(dst) as z:
        m.check(z.namelist()==[dst.stem+".csv"] and z.infolist()[0].file_size<=2_500_000_000,
                "Unexpected ZIP")
    if not sig.exists():
        write(sig,text)
    return [day,asset,digest,dst.stat().st_size,str(dst.relative_to(m.BASE))]


def run():
    tasks=jobs()
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    missing=sum(not path(*key).exists() for key in tasks)
    print("Needed",len(tasks),"missing",missing,flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(get,tasks))
    file=OUT/"archives.csv"
    m.save_csv(file,"day asset digest bytes path",rows)
    result=dict(files=len(rows),size=sum(r[3] for r in rows),digest=m.digest(file),
                plan=m.digest(m.BASE/"plan104.json"),signals=m.digest(s.ROOT/"signals.json"),
                code=m.digest(m.BASE/"source104.py"))
    m.atomic(OUT/"source.json",json.dumps(result,indent=2))
    print(result)


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"source104.lock") as locked:
        if locked:
            run()
