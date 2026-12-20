"""Checked Binance USD-M daily metrics for preselected spot selloffs, not trade endpoints."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime
from hashlib import sha256
from io import BytesIO,StringIO
import math
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen
from zipfile import ZipFile
import time

from daily_policy import SYMBOLS
from market import stamp
from report import save_csv

BASE="https://data.binance.vision/data/futures/um/daily/metrics/"
ROOT=Path("data/open_interest")
OUT=Path("reports/daily/open-interest")
SOURCE=OUT.parent/"btc-lead/fall/signals.csv"


def signals(level=.01):
    seen=set()
    with SOURCE.open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if (r["rule"]!="flow" or float(r["threshold"])!=level or r["rank"]!="1" or float(r["lag"])<=0):
                continue
            dt=datetime.strptime(r["decision_utc"],"%Y-%m-%d %H:%M")
            day=dt.date().isoformat()
            minute=dt.hour*60+dt.minute
            if day in seen or not 65<=minute<=1170 or r["asset"] not in SYMBOLS:
                raise ValueError("Invalid spot decision")
            seen.add(day)
            yield day,minute,r["asset"]


def decode(content,asset,day):
    data={}
    repeated=set()
    reader=csv.DictReader(StringIO(content.decode("utf-8-sig")))
    required={"create_time","symbol","sum_open_interest"}
    if not required<=set(reader.fieldnames or []):
        raise ValueError("Missing open interest fields")
    for r in reader:
        ts=datetime.fromisoformat(r["create_time"])
        if ts.date().isoformat()!=day or ts.tzinfo or r["symbol"]!=asset+"USDT":
            raise ValueError(f"Misaligned daily metrics {asset} {day}")
        if ts.minute%5 or ts.second or ts.microsecond:
            continue
        k=ts.hour*60+ts.minute
        if k in data:
            repeated.add(k)
        try:
            value=float(r["sum_open_interest"])
        except (ValueError,TypeError):
            value=0.
        data[k]=value if 0<value<math.inf else None
    return {k:v for k,v in data.items() if k not in repeated and v is not None}


def fetch(url):
    for attempt in range(3):
        try:
            with urlopen(url,timeout=20) as res:
                return res.read(1_000_000)
        except OSError as exc:
            if (isinstance(exc,HTTPError) and exc.code<500) or attempt==2:
                raise
            time.sleep(2**attempt)


def read(asset,day,online=False):
    if asset not in SYMBOLS or not stamp("2022-01-01")<=stamp(day)<stamp("2026-12-01"):
        raise ValueError("Unexpected archive selection")
    pair=asset+"USDT"
    name=f"{pair}-metrics-{day}.zip"
    path,sig=ROOT/name,ROOT/(name+".CHECKSUM")
    existing=path.exists() and sig.exists()
    if online and not existing:
        url=f"{BASE}{pair}/{name}"
        checksum=fetch(url+".CHECKSUM")
        raw=fetch(url)
    else:
        checksum=sig.read_bytes()
        raw=path.read_bytes()
    digest=sha256(raw).hexdigest()
    if digest!=checksum.decode().split()[0]:
        raise ValueError("Invalid metrics checksum "+name)
    with ZipFile(BytesIO(raw)) as z:
        data=decode(z.read(name[:-3]+"csv"),asset,day)
    if not existing:
        path.write_bytes(raw)
        sig.write_bytes(checksum)
    return data,digest


def collect(online=False,level=.01):
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    jobs=list(signals(level))
    def job(item):
        day,d,asset=item
        try:
            data,digest=read(asset,day,online)
        except HTTPError as exc:
            if exc.code!=404:
                raise
            return [day,d,asset,0,"missing"]
        return [day,d,asset,len(data),digest]
    print(len(jobs),"daily metrics archives",flush=True)
    rows=[]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for k in range(0,len(jobs),20):
            rows.extend(pool.map(job,jobs[k:k+20]))
            print(len(rows),rows[-1][0],sum(r[-1]=="missing" for r in rows),"unavailable",flush=True)
    save_csv(OUT/f"archives-{level:g}.csv","day decision_minute asset samples sha256",rows)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    p.add_argument("--level",type=float,choices=(.005,.01),default=.01)
    args=p.parse_args()
    collect(args.download,args.level)
