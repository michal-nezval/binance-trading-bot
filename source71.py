"""Verify and cache only the USDC day archives required by the frozen model."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zipfile import ZipFile
from threading import Lock
import shutil
import time
import json
import numpy as np
from timing70 import DATES,ASSETS,LAST,digest,utc,check,save_csv,atomic,lower_priority
from source67 import ROOT,MAX,usage,check_space,public,write
from history24_source import EARLIEST,LAST as ARCHIVE_END,target
from datetime import date

OUT = Path("reports/limit71")
SPEC = json.loads(Path("plan71.json").read_text())
LOCK = Lock()


def original():
    path = Path("reports/tails68/scores.npz")
    check(digest(path)==SPEC["baseline"],"Changed model 68")
    with np.load(path,allow_pickle=False) as data:
        np.testing.assert_array_equal(data["t"],DATES)
        p = data["USDC"]
    check(p.shape==(len(DATES),LAST,len(ASSETS)) and np.isfinite(p).all(),"Bad forecast matrix")
    return p


def days(p):
    a = p.argmax(2)
    return sorted({(utc(int(DATES[d]))[:10],ASSETS[a[d,i]]) for d,i in np.argwhere(p.max(2)>0)})


def location(day,asset):
    check(asset in ASSETS and date(2025,1,1)<=date.fromisoformat(day)<date(2026,12,1),"Invalid archive")
    if EARLIEST<=date.fromisoformat(day)<=ARCHIVE_END:
        existing = target(day,0,asset,"raw",quote="USDC")
        if existing.exists() and existing.with_suffix(".zip.CHECKSUM").exists():
            return existing
    return ROOT/f"{asset}USDC-trades-{day}.zip"


def request(url,cap):
    for i in range(3):
        try:
            return public(url,cap)
        except OSError as err:
            if i==2 or getattr(err,"code",None) in (403,404,429):
                raise
            time.sleep(2**i)


def fetch(key):
    d,a = key
    p = location(d,a)
    url = f"https://data.binance.vision/data/spot/daily/trades/{a}USDC/{p.name}"
    sig = p.with_suffix(".zip.CHECKSUM")
    text = sig.read_text(encoding="ascii") if sig.exists() else request(url+".CHECKSUM",1024).decode("ascii")
    fields = text.split()
    check(len(fields)==2 and fields[1].lstrip("*")==p.name and len(fields[0])==64,"Bad checksum header")
    if not p.exists():
        from hashlib import sha256
        body = request(url,MAX)
        check(sha256(body).hexdigest()==fields[0],"Bad official digest")
        with LOCK:
            occupied = sum(f.stat().st_size for f in ROOT.glob("*") if f.is_file())
            check(occupied+len(body)<=SPEC["extra_bytes"],"Research cache full")
            check_space(initial+occupied,len(body),shutil.disk_usage(ROOT).free)
            write(p,body)
    check(digest(p)==fields[0],"Changed raw file")
    with ZipFile(p) as arc:
        check(arc.namelist()==[p.stem+".csv"] and arc.infolist()[0].file_size<=2_500_000_000,"Unexpected archive")
    if not sig.exists():
        write(sig,text.encode("ascii"))
    return [d,a,p.stat().st_size,fields[0],str(p.relative_to(ROOT.parents[1]))]


if __name__=="__main__":
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    initial = usage()+usage("USDC")
    jobs = days(original())
    print("Required",len(jobs),flush=True)
    rows = []
    with ThreadPoolExecutor(2) as pool:
        for r in pool.map(fetch,jobs):
            rows.append(r)
            if len(rows)%10==0:
                print(len(rows),sum(v[2] for v in rows),flush=True)
    save_csv(OUT/"archives.csv","day asset bytes sha path",rows)
    atomic(OUT/"sources.json",json.dumps(dict(spec=SPEC,archives=digest(OUT/"archives.csv"),
           code=digest(Path(__file__)),files=len(rows),size=sum(r[2] for r in rows)),indent=2))
