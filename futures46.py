"""Only public historical BTCUSDT USD-M minute bars. No exchange accounts or orders."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import os
import shutil
import numpy as np
from usdc28 import fetch, verify, stamp, parse, following, months, atomic
from minute_spot import read as spot

ROOT = Path("data/futures46")
BASE = "https://data.binance.vision/data/futures/um/monthly/klines/BTCUSDT/1m/"
MONTHS = tuple(months("2024-04","2026-12"))
LIMIT = 16_000_000


def decode(month,body,checksum):
    if month not in MONTHS:
        raise ValueError("Unexpected month")
    filename = "BTCUSDT-1m-"+month+".zip"
    sha = verify(body,checksum,filename)
    with ZipFile(BytesIO(body)) as archive:
        name = filename[:-3]+"csv"
        if archive.namelist()!=[name] or archive.getinfo(name).file_size>LIMIT:
            raise ValueError("Unexpected archive layout")
        raw = archive.read(name)
    if raw.startswith(b"open_time,"):
        raw = raw.split(b"\n",1)[1]
    data = parse(raw,stamp(month+"-01"),stamp(following(month)+"-01"))
    if not np.isfinite(data).all():
        raise ValueError("Incomplete month "+month)
    return data,sha


def read(month,*,download=False):
    if month not in MONTHS:
        raise ValueError("Unexpected month")
    file = ROOT/("BTCUSDT-1m-"+month+".zip")
    sig = file.with_suffix(".zip.CHECKSUM")
    if download and not (file.exists() and sig.exists()):
        check = fetch(BASE+sig.name,1024)
        body = fetch(BASE+file.name,LIMIT)
    else:
        body,check = file.read_bytes(),sig.read_bytes()
    data,sha = decode(month,body,check)
    for path,content in ((file,body),(sig,check)):
        if not path.exists() and download:
            tmp = path.with_suffix(path.suffix+".part")
            tmp.write_bytes(content)
            os.replace(tmp,path)
        elif path.read_bytes()!=content:
            raise ValueError("Local copy conflicts with archive "+path.name)
    return data,dict(month=month,sha256=sha,bytes=len(body),minutes=len(data),empty=int((data[:,5]==0).sum()))


def get(month):
    data,info = read(month,download=True)
    other = spot("BTC",month)
    if other.shape!=data.shape or not np.isfinite(other).all():
        raise ValueError("Missing spot data")
    return info


if __name__=="__main__":
    ROOT.mkdir(exist_ok=True,parents=True)
    if shutil.disk_usage(ROOT).free<41_000_000_000:
        raise ValueError("Free disk reserve")
    records = []
    with ThreadPoolExecutor(3) as pool:
        for info in pool.map(get,MONTHS):
            records.append(info)
            print(*info.values(),flush=True)
    atomic(ROOT/"manifest.json",json.dumps(dict(base=BASE,files=records),indent=2))
