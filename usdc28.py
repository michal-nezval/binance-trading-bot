"""Isolated public Binance Spot monthly archive for the account 11 comparison."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import time
from urllib.request import urlopen
from zipfile import ZipFile

from market import stamp
from minute_spot import parse
from report import atomic
from spot_archive import ASSETS,months,following

ROOT = Path("data/usdc28")
START,END = "2024-04","2026-12"
BASE = "https://data.binance.vision/data/spot/monthly/klines/"
LIMIT = 16_000_000


def name(asset,month):
    if asset not in ASSETS or month not in months(START,END):
        raise ValueError("Unexpected pair or month")
    return f"{asset}USDC-1m-{month}.zip"


def fetch(url,cap):
    for i in range(4):
        try:
            with urlopen(url,timeout=35) as response:
                body = response.read(cap+1)
            if not 0<len(body)<=cap:
                raise ValueError("Bad file size")
            return body
        except OSError:
            if i==3:
                raise
            time.sleep(2**i)


def verify(body,checksum,filename):
    tokens = checksum.decode("ascii").strip().split()
    if (len(tokens)!=2 or tokens[1].lstrip("*")!=filename or
            sha256(body).hexdigest()!=tokens[0]):
        raise ValueError("Bad checksum for "+filename)
    return tokens[0]


def decode(body,asset,month):
    with ZipFile(BytesIO(body)) as archive:
        filename = name(asset,month)[:-3]+"csv"
        if archive.namelist()!=[filename] or archive.getinfo(filename).file_size>LIMIT:
            raise ValueError("Unexpected zip content")
        return parse(archive.read(filename),stamp(month+"-01"),stamp(following(month)+"-01"))


def read(asset,month):
    path = ROOT/name(asset,month)
    body = path.read_bytes()
    verify(body,path.with_suffix(".zip.CHECKSUM").read_bytes(),path.name)
    return decode(body,asset,month)


def get(job):
    asset,month = job
    path = ROOT/name(asset,month)
    sig = path.with_suffix(".zip.CHECKSUM")
    url = BASE+asset+"USDC/1m/"+path.name
    if path.exists() and sig.exists():
        body,checksum = path.read_bytes(),sig.read_bytes()
    else:
        checksum = fetch(url+".CHECKSUM",1024)
        body = fetch(url,LIMIT)
    h = verify(body,checksum,path.name)
    bars = decode(body,asset,month)
    for dst,data in ((path,body),(sig,checksum)):
        if not dst.exists():
            tmp = dst.with_suffix(dst.suffix+".part")
            tmp.write_bytes(data)
            os.replace(tmp,dst)
        elif dst.read_bytes()!=data:
            raise ValueError("Conflicting local file "+str(dst))
    return path.name,dict(sha256=h,size=len(body),minutes=len(bars),empty=int(sum(bars[:,5]==0)))


def main():
    ROOT.mkdir(exist_ok=True,parents=True)
    if shutil.disk_usage(ROOT).free<41_000_000_000:
        raise ValueError("Insufficient reserve")
    files = {}
    jobs = [(a,m) for m in reversed(list(months(START,END))) for a in ASSETS]
    with ThreadPoolExecutor(6) as pool:
        for key,row in pool.map(get,jobs):
            files[key] = row
            if len(files)%16==0:
                print(len(files),len(jobs),sum(v["size"] for v in files.values()),flush=True)
    if len(files)!=len(jobs):
        raise ValueError("Incomplete month list")
    atomic(ROOT/"manifest.json",json.dumps(files,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
