"""Additional old-period test, only acquiring the public Binance spot trades of fixed candidates."""
from concurrent.futures import ThreadPoolExecutor
import json
from zipfile import ZipFile
from hashlib import sha256
import shutil
import numpy as np
import source110 as src
from long122 import a,m,d,g,t,ROOT,HISTORY,BOUNDARY,version

CACHE=m.BASE/"data/archives122"
CAP=2_000_000_000


def inputs():
    info=a.ready94.load(ROOT/"fit.json")
    path=ROOT/"scores.npz"
    m.check(info["code"]==version() and info["sha"]==m.digest(path),"Wrong forecasts")
    with np.load(path,allow_pickle=False) as z:
        m.check(tuple(z["days"])==HISTORY and tuple(z["assets"])==m.ASSETS
                and tuple(z["fields"])==t.FIELDS,"Misaligned scores")
        return z["scores"]


def requests(scores):
    jobs=set()
    for col in (1,2):
        p=scores[:BOUNDARY,...,col]
        i,j=np.nonzero(g.breadth(p))
        jobs.update((HISTORY[n],m.ASSETS[k]) for n,k in zip(i,p[i,j].argmax(1),strict=True))
    m.check(all(day in HISTORY[:BOUNDARY] and asset in m.ASSETS for day,asset in jobs),"Wrong source request")
    return sorted(jobs)


def path(day,asset):
    prev=src.path(day,asset)
    if prev.is_file() and prev.with_suffix(".zip.CHECKSUM").is_file():
        return prev
    return CACHE/prev.name


def fetch(job):
    day,asset=job
    dst=path(day,asset)
    url=f"https://data.binance.vision/data/spot/daily/trades/{asset}USDC/{dst.name}"
    sig=dst.with_suffix(".zip.CHECKSUM")
    body=sig.read_bytes() if sig.exists() else src.request(url+".CHECKSUM",1024)
    sha,name=body.decode("ascii").split()
    m.check(name.lstrip("*")==dst.name and len(sha)==64,"Wrong archive identity")
    if not dst.exists():
        data=src.request(url,src.MAX)
        m.check(sha256(data).hexdigest()==sha,"Bad checksum")
        with src.LOCK:
            size=sum(p.stat().st_size for p in CACHE.iterdir() if p.is_file())
            m.check(size+len(data)+65536<=CAP and shutil.disk_usage(CACHE).free>src.FLOOR+len(data),
                    "Archive limit")
            src.write(dst,data)
    m.check(m.digest(dst)==sha,"Changed ZIP")
    with ZipFile(dst) as z:
        m.check(z.namelist()==[dst.stem+".csv"] and z.infolist()[0].file_size<=2_500_000_000,"Unexpected ZIP")
    if not sig.exists():
        src.write(sig,body)
    return [day,asset,sha,dst.stat().st_size,str(dst.relative_to(m.BASE))]


def run():
    CACHE.mkdir(exist_ok=True,parents=True)
    jobs=requests(inputs())
    print(len(jobs),"archives",sum(not path(*k).exists() for k in jobs),"missing",flush=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(fetch,jobs))
    file=ROOT/"archives.csv"
    m.save_csv(file,"day asset digest bytes path",rows)
    info=dict(digest=m.digest(file),fit=m.digest(ROOT/"fit.json"),code=m.digest(m.BASE/"archives122.py"),
              count=len(jobs),bytes=sum(r[3] for r in rows))
    m.atomic(ROOT/"archives.json",json.dumps(info,indent=2))
    print(info["bytes"])


if __name__=="__main__":
    m.lower_priority()
    run()
