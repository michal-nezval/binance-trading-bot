"""Verify archived monthly USDC candles and fill the final partial month from Binance."""
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from datetime import date
from io import BytesIO
from zipfile import ZipFile
from urllib.error import HTTPError, URLError
import shutil
import time

from history24_source import BASE, FLOOR, LAST, public, write
from intraday40 import DAY, ASSETS, stamp
from minute_spot import parse
from usdc28 import ROOT as MONTHS, name, verify, decode


ROOT=BASE/"data/market92"
DAILY=ROOT/"daily"
TAIL=tuple(f"2026-12-{i:02d}" for i in range(1,LAST.day+1))


def daily_path(day,asset):
    if day not in TAIL or asset not in ASSETS:
        raise ValueError("Unexpected partial month")
    return DAILY/f"{asset}USDC-1m-{day}.zip"


def unpack(body,sig,path,day):
    sha=verify(body,sig,path.name)
    with ZipFile(BytesIO(body)) as z:
        if z.namelist()!=[path.stem+".csv"] or z.infolist()[0].file_size>2_000_000:
            raise ValueError("Unexpected public candle ZIP")
        x=parse(z.read(z.namelist()[0]),stamp(day),stamp(day)+DAY)
    return x,sha


@lru_cache(maxsize=3)
def monthly(asset,month):
    path=MONTHS/name(asset,month)
    body=path.read_bytes()
    sha=verify(body,path.with_suffix(".zip.CHECKSUM").read_bytes(),path.name)
    return decode(body,asset,month),sha


def candles(day,asset):
    if day in TAIL:
        path=daily_path(day,asset)
        return unpack(path.read_bytes(),path.with_suffix(".zip.CHECKSUM").read_bytes(),path,day)
    raw,sha=monthly(asset,day[:7])
    start=(date.fromisoformat(day).day-1)*1440
    return raw[start:start+1440],sha


def fetch(job):
    day,asset=job
    path=daily_path(day,asset)
    checksum=path.with_suffix(".zip.CHECKSUM")
    if path.exists() and checksum.exists():
        candles(day,asset)
        return path.stat().st_size
    url=f"https://data.binance.vision/data/spot/daily/klines/{asset}USDC/1m/{path.name}"
    for i in range(3):
        try:
            sig=public(url+".CHECKSUM",1024)
            body=public(url,1_000_000)
            break
        except HTTPError as exc:
            if exc.code<500 or i==2:
                raise
        except (URLError,TimeoutError):
            if i==2:
                raise
        time.sleep(3*(i+1))
    unpack(body,sig,path,day)
    write(path,body)
    write(checksum,sig)
    return len(body)


if __name__=="__main__":
    DAILY.mkdir(exist_ok=True,parents=True)
    if shutil.disk_usage(ROOT).free<FLOOR+1_000_000_000:
        raise RuntimeError("Low disk space")
    with ThreadPoolExecutor(max_workers=3) as pool:
        for day in TAIL:
            print(day,sum(pool.map(fetch,[(day,a) for a in ASSETS])),flush=True)
