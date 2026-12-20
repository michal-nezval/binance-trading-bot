"""Checked monthly Binance spot archives. All internal times are UTC milliseconds."""
import argparse
import csv
import hashlib
import io
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import market

ASSETS = ("BTC", "ETH", "BNB", "SOL", "XRP", "ADA", "LINK", "DOGE")
CONTROL = ("LTC", "BCH", "ETC", "XLM", "TRX", "DOT", "ATOM", "UNI")
HOLDOUT = ("AVAX", "NEAR", "AAVE", "FIL", "ALGO", "VET", "THETA", "SUSHI")
# Frozen fourth panel for comparing paper accounts 8 and 9 only. Never include it in NAMES.
BLIND = ("HBAR", "ICP", "GRT", "SAND", "MANA", "XTZ", "CHZ", "ZEC")
EARLY = ("BTC", "ETH", "BNB", "XRP", "ADA", "LTC", "TRX", "XLM")
ROOT = Path("data/spot")
BASE = "https://data.binance.vision/data/spot/monthly/klines/"
DAY = 96 * market.STEP
HALTS = tuple(map(market.stamp, (
    "2021-02-11", "2021-03-06", "2021-04-20", "2021-04-25",
    "2021-08-13", "2021-09-29", "2021-12-24", "2023-03-24")))


def following(month):
    year, m = map(int, month.split("-"))
    return f"{year + (m == 12):04d}-{m%12+1:02d}"


def months(start, end):
    while start < end:
        yield start
        start = following(start)


def fetch(url):
    for attempt in range(3):
        try:
            with urlopen(url, timeout=30) as resp:
                return resp.read(10_000_000)
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2**attempt)


def checked_month(asset,month,download=False):
    if asset not in ASSETS + CONTROL + HOLDOUT + BLIND:
        raise ValueError(asset)
    start = market.stamp(month+"-01")
    end = market.stamp(following(month)+"-01")
    symbol = asset+"USDT"
    name = f"{symbol}-15m-{month}.zip"
    path = ROOT/name
    checksum = ROOT/(name+".CHECKSUM")
    if download and not (path.exists() and checksum.exists()):
        url = f"{BASE}{symbol}/15m/{name}"
        signature = fetch(url+".CHECKSUM")
        data = fetch(url)
        if hashlib.sha256(data).hexdigest() != signature.decode().split()[0]:
            raise ValueError(name)
        path.write_bytes(data)
        checksum.write_bytes(signature)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != checksum.read_text().split()[0]:
        raise ValueError(f"SHA256: {path}")
    with ZipFile(io.BytesIO(data)) as archive:
        rows = list(csv.reader(io.StringIO(archive.read(name[:-3]+"csv").decode("ascii"))))
    for row in rows:
        unit = 1000 if int(row[0]) > 10**15 else 1
        row[0], row[6] = int(row[0])//unit, int(row[6])//unit
    return start,end,path,rows


def read_month(asset, month, download=False, *, turnover=None, flow=None):
    start,end,path,rows=checked_month(asset,month,download)
    bars = []
    for halt in HALTS:
        if start <= halt < end:
            # Explicitly quarantine incomplete days for all assets.
            bars += market.parse([r for r in rows if start <= r[0] < halt], start)
            if bars[-1].t + market.STEP != halt:
                raise ValueError(f"Incomplete before halt: {path}")
            start = halt + DAY
    bars += market.parse([r for r in rows if r[0] >= start], start)
    if bars[-1].t + market.STEP != end:
        raise ValueError(f"Incomplete: {path}")
    if turnover is not None:
        for r in rows:
            amount = float(r[7])
            if not 0 <= amount < float("inf"):
                raise ValueError(f"Bad turnover: {path}")
            turnover[asset,r[0]] = amount
    if flow is not None:
        for r in rows:
            total,buy = float(r[7]),float(r[10])
            if not (0 <= buy <= total < float("inf")):
                raise ValueError(f"Bad taker volume: {path}")
            flow[r[0]] = (total,buy)
    return bars


def download_month(job,*,early=False):
    asset, month = job
    try:
        if early:
            checked_month(asset,month,True)
        else:
            read_month(asset, month, download=True)
    except Exception as exc:
        return (asset, month, str(exc))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("start")
    p.add_argument("end", help="first month EXCLUDED")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--control", action="store_true")
    group.add_argument("--holdout", action="store_true")
    group.add_argument("--blind", action="store_true")
    group.add_argument("--early", action="store_true")
    args = p.parse_args()
    ROOT.mkdir(exist_ok=True, parents=True)
    assets = EARLY if args.early else BLIND if args.blind else HOLDOUT if args.holdout else CONTROL if args.control else ASSETS
    jobs = [(a, m) for m in months(args.start, args.end) for a in assets]
    with ThreadPoolExecutor(max_workers=5) as pool:
        failures = []
        for i, error in enumerate(pool.map(lambda job: download_month(job,early=args.early), jobs), 1):
            if error:
                print(error, flush=True)
                failures.append(error)
            if i % 32 == 0:
                print(f"{i}/{len(jobs)}", flush=True)
        print(f"{len(jobs)} files, {len(failures)} errors")
        if failures:
            raise SystemExit(1)
