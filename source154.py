"""Fetch only the missing public spot data required by precommitted 153 event days."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from threading import Lock
from zipfile import ZipFile
from io import BytesIO
import json
import shutil
import candles92
import source145 as old
import score153 as q
from score153 import m,TEST,LOAD

ROOT=m.BASE/"reports/transfer154"
CACHE=m.BASE/"data/transfer154"
LIMIT=3_000_000_000
LOCK=Lock()


def version():
    return dict(q.version(),**old.version(),**{k:m.digest(m.BASE/k) for k in ("plan154.json","source154.py",
         "reports/transfer145/selection.json","reports/transfer145/months.json","reports/shock153/result.json",
         "reports/shock153/audit.json","candles92.py","tape71.py")})


def selection():
    m.check(LOAD(q.ROOT/"result.json")["code"]==q.version() and LOAD(q.ROOT/"audit.json")["source"]==
            m.digest(q.ROOT/"result.json"),"Invalid 153")
    assets=old.selection()
    events=q.read()
    days=[day for day in TEST if 200 in events[day]]
    m.check(len(days)==45 and len(assets)==8 and set(assets).isdisjoint(m.ASSETS),"Wrong transfer set")
    return assets,days


def fetch(job):
    asset,day,kind=job
    sym=asset+"USDC"
    path=CACHE/f"{sym}-{kind}-{day}.zip"
    prior=old.CACHE/path.name
    if prior.is_file():
        path=prior
    sig=path.with_suffix(".zip.CHECKSUM")
    route=f"trades/{sym}/" if kind=="trades" else f"klines/{sym}/1m/"
    url="https://data.binance.vision/data/spot/daily/"+route+path.name
    text=sig.read_bytes() if sig.exists() else old.src.request(url+".CHECKSUM",1024)
    data=path.read_bytes() if path.exists() else old.src.request(url,old.src.MAX if kind=="trades" else 2000000)
    sha=old.u.verify(data,text,path.name)
    with ZipFile(BytesIO(data)) as archive:
        m.check(archive.namelist()==[path.stem+".csv"] and archive.infolist()[0].file_size<2_500_000_000,"Wrong ZIP")
    if kind=="1m":
        candles92.unpack(data,text,path,day)
    with LOCK:
        if not path.exists() or not sig.exists():
            used=sum(p.stat().st_size for p in CACHE.iterdir() if p.is_file())
            m.check(path.parent==CACHE and used+len(data)+len(text)<=LIMIT
                    and shutil.disk_usage(CACHE).free>old.src.FLOOR+len(data),"Archive budget")
            for dest,val in ((path,data),(sig,text)):
                if not dest.exists():
                    old.src.write(dest,val)
    return dict(asset=asset,day=day,kind=kind,path=str(path),sha=sha,size=len(data))


def run():
    code=version()
    assets,days=selection()
    jobs=[(asset,day,kind) for day in days for asset in assets
          for kind in (("trades","1m") if day.startswith("2026-12") else ("trades",))]
    for folder in (CACHE,ROOT):
        folder.mkdir(exist_ok=True,parents=True)
    records=[]
    failed=[]
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures={pool.submit(fetch,j):j for j in jobs}
        for future in as_completed(futures):
            try:
                records.append(future.result())
            except Exception as exc:
                failed.append([*futures[future],str(exc)[:180]])
                if len(failed)==1:
                    print(failed[0],flush=True)
                if len(failed)==3 and not records:
                    for remaining in futures:
                        remaining.cancel()
                    raise
            if len(records)%40==0:
                print(len(records),len(jobs),sum(r["size"] for r in records),flush=True)
    if failed:
        m.atomic(ROOT/"failed.json",json.dumps(failed,indent=2))
    m.check(not failed and len(records)==len(jobs) and code==version(),"Missing data or source drift")
    records.sort(key=lambda r:(r["day"],r["asset"],r["kind"]))
    m.atomic(ROOT/"manifest.json",json.dumps(dict(code=code,assets=assets,days=days,records=records),indent=2))
    print(len(records),sum(r["size"] for r in records),flush=True)


if __name__=="__main__":
    m.lower_priority()
    run()
