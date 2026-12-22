"""Bounded public USDC archive. Lock symbol selection before reading evaluation months."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import shutil
from threading import Lock
from urllib.error import HTTPError
from zipfile import ZipFile
import numpy as np
import spot_archive as spot
import usdc28 as u
import source110 as src
from source110 import m
import execution135 as e

POOL=spot.CONTROL+spot.HOLDOUT
MONTHS=tuple(spot.months("2025-07","2026-12"))
DAYS=tuple(d for d in e.prior.WINDOWS["prints"] if "2025-07-01"<=d<"2026-12-01")
RANK="2025-06"
ROOT=m.BASE/"reports/transfer145"
CACHE=m.BASE/"data/transfer145"
LIMIT=2_000_000_000
LOCK=Lock()


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan145.json","source145.py","source110.py","usdc28.py",
            "minute_spot.py","spot_archive.py","history24_source.py","reports/paths134/fit.json",
            "reports/size135/result.json","reports/size135/audit.json")}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fetch(asset,date,kind,online=False):
    candle=kind=="1m"
    m.check(asset in POOL and kind in ("1m","trades") and
            (date in (RANK,*MONTHS) if candle else date in DAYS),"Invalid archive request")
    symbol=asset+"USDC"
    path=CACHE/f"{symbol}-{kind}-{date}.zip"
    sig=path.with_suffix(".zip.CHECKSUM")
    route=f"monthly/klines/{symbol}/1m/" if candle else f"daily/trades/{symbol}/"
    url="https://data.binance.vision/data/spot/"+route+path.name
    cap=u.LIMIT if candle else src.MAX
    if not online:
        m.check(path.is_file() and sig.is_file(),"Missing "+path.name)
    checksum=sig.read_bytes() if sig.exists() else src.request(url+".CHECKSUM",1024)
    body=path.read_bytes() if path.exists() else src.request(url,cap)
    sha=u.verify(body,checksum,path.name)
    m.check(len(body)<=cap,"Archive too large")
    with ZipFile(BytesIO(body)) as z:
        member=path.stem+".csv"
        m.check(z.namelist()==[member] and z.getinfo(member).file_size<=(u.LIMIT if candle else 2_500_000_000),
                "Unknown ZIP")
        raw=z.read(member) if candle else None
    if online and (not path.exists() or not sig.exists()):
        with LOCK:
            used=sum(p.stat().st_size for p in CACHE.iterdir() if p.is_file())
            m.check(used+len(body)+len(checksum)<=LIMIT and shutil.disk_usage(CACHE).free>src.FLOOR+len(body),
                    "Data ceiling")
            for dest,val in ((path,body),(sig,checksum)):
                if not dest.exists():
                    src.write(dest,val)
    return dict(asset=asset,day=date,path=str(path),sha=sha,size=len(body)),raw


def bars(asset,month,online=False):
    info,raw=fetch(asset,month,"1m",online)
    start=m.stamp(month+"-01")
    stop=m.stamp(spot.following(month)+"-01")
    if month==RANK and int(raw.split(b",",1)[0])>start*1000:
        return info,None
    data=u.parse(raw,start,stop).reshape(-1,1440,8)
    m.check(np.isfinite(data).all() and (data[:,:,6]>=0).all(),"Unusable month")
    return info,data


def rank(asset):
    try:
        info,data=bars(asset,RANK,True)
    except HTTPError as exc:
        if exc.code!=404:
            raise
        return dict(asset=asset,status="unavailable")
    if data is None:
        return dict(**info,status="partial")
    flow=data[:,:,5].sum(1)
    m.check(len(flow)==30,"Incomplete selection month")
    return dict(**info,status="eligible" if min(flow)>0 else "inactive",turnover=float(np.median(flow)))


def choose(rows):
    eligible=[r for r in rows if r["status"]=="eligible"]
    m.check(len(eligible)>=8 and len(set(r["asset"] for r in rows))==len(rows),"Insufficient ranking")
    return [r["asset"] for r in sorted(eligible,key=lambda v:(-v["turnover"],v["asset"]))[:8]]


def select():
    path=ROOT/"selection.json"
    if not path.exists():
        m.check(len(POOL)==16 and set(POOL).isdisjoint(m.ASSETS) and len(MONTHS)==17 and len(DAYS)==518,
                "Invalid universe")
        with ThreadPoolExecutor(max_workers=4) as pool:
            rows=list(pool.map(rank,POOL))
        for r in rows:
            print(r["asset"],r["status"],round(r.get("turnover",0)),flush=True)
        picked=choose(rows)
        with path.open("x",encoding="utf-8") as file:
            json.dump(dict(code=version(),rows=rows,assets=picked),file,indent=2,allow_nan=False)
    print(selection())


def selection():
    info=load(ROOT/"selection.json")
    m.check(info["code"]==version() and info["assets"]==choose(info["rows"]) and
            [r["asset"] for r in info["rows"]]==list(POOL),"Changed rank")
    for r in info["rows"]:
        if r["status"]!="unavailable":
            ref,data=bars(r["asset"],RANK)
            m.check(ref["sha"]==r["sha"],"Ranking source changed")
            if data is not None:
                m.check(float(np.median(data[:,:,5].sum(1)))==r["turnover"],"Ranking mismatch")
    return info["assets"]


def download():
    assets=selection()
    jobs=[(k,d) for d in MONTHS for k in assets]
    refs=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for record in pool.map(lambda job:bars(*job,True)[0],jobs):
            refs.append(record)
            if len(refs)%16==0:
                print(len(refs),len(jobs),flush=True)
    m.atomic(ROOT/"months.json",json.dumps(dict(selection=m.digest(ROOT/"selection.json"),records=refs),indent=2))
    print(len(refs),sum(r["size"] for r in refs))


if __name__=="__main__":
    m.lower_priority()
    parser=argparse.ArgumentParser()
    parser.add_argument("step",choices=("select","download"))
    args=parser.parse_args()
    for folder in (CACHE,ROOT):
        folder.mkdir(parents=True,exist_ok=True)
    (select if args.step=="select" else download)()
