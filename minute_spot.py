"""Checked 1-minute spot series for intra-candle research. Public monthly archives only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from market import stamp
from minute_audit import MINUTE
from spot_archive import ASSETS, BASE, DAY, HALTS, fetch, following, months

ROOT = Path("data/minute_spot")
DEV = ("ETH","SOL")
CHECK = ("XRP","DOGE")
START, SPLIT, END = "2022-01","2025-01","2026-12"
# The SOL archive omits 16:39 UTC on this date. Quarantine across both pairs.
EXCLUDED = HALTS + (stamp("2023-02-14"),)


def parse(data, start, end):
    rows = np.loadtxt(BytesIO(data),delimiter=",",usecols=(0,1,2,3,4,5,6,7,8,10),ndmin=2)
    if not np.all(np.isfinite(rows)):
        raise ValueError("Non-finite minute row")
    t,op,hi,lo,cl,base,close_t,total,trades,taker = rows.T
    units = np.where(t>1e15,1000,1)
    ts = t/units
    valid = ~np.isin(ts//DAY*DAY,EXCLUDED)
    if not np.all((close_t==t+MINUTE*units-1)[valid]):
        raise ValueError("Minute boundary mismatch")
    if np.any((lo<=0)|(lo>np.minimum(op,cl))|(hi<np.maximum(op,cl))|
              (base<0)|(total<0)|(taker<0)|(taker>total)|(trades<0)|
              ((total>0)!=(base>0))|(total<base*lo*.9999)|(total>base*hi*1.0001)):
        raise ValueError("Bad price, volume or taker data")
    grid = np.arange(start,end,MINUTE)
    keep = ~np.isin(grid//DAY*DAY,EXCLUDED)
    if not np.array_equal(grid[keep],ts[valid]):
        raise ValueError("Missing or repeated minute")
    result = np.full((len(grid),8),np.nan)
    result[keep] = rows[valid][:,[1,2,3,4,5,7,8,9]]
    return result


def read(asset, month, download=False):
    if asset not in ASSETS:
        raise ValueError(asset)
    start, end = stamp(month+"-01"),stamp(following(month)+"-01")
    symbol = asset+"USDT"
    name = f"{symbol}-1m-{month}.zip"
    path, checksum = ROOT/name, ROOT/(name+".CHECKSUM")
    if download and not (path.exists() and checksum.exists()):
        url = f"{BASE}{symbol}/1m/{name}"
        sig = fetch(url+".CHECKSUM")
        data = fetch(url)
        if sha256(data).hexdigest()!=sig.decode().split()[0]:
            raise ValueError(name)
        path.write_bytes(data)
        checksum.write_bytes(sig)
    data = path.read_bytes()
    if sha256(data).hexdigest()!=checksum.read_text().split()[0]:
        raise ValueError(name)
    with ZipFile(BytesIO(data)) as archive:
        return parse(archive.read(name[:-3]+"csv"),start,end)


def load(asset, start, end):
    return np.concatenate([read(asset,m) for m in months(start,end)]).T


def validate(job):
    asset,m = job
    try:
        read(asset,m,True)
    except Exception as exc:
        return asset,m,str(exc)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("panel",choices=["dev","recent","check","btc","turn2021","websocket"])
    args=p.parse_args()
    ROOT.mkdir(exist_ok=True,parents=True)
    assets = {"check":CHECK,"btc":("BTC",)}.get(args.panel,DEV)
    start = SPLIT if args.panel=="recent" else START
    end = SPLIT if args.panel=="dev" else END
    if args.panel=="turn2021":
        assets,start,end=("BTC",)+DEV+CHECK,"2021-02","2022-01"
    if args.panel=="websocket":
        assets,start,end=ASSETS,START,END
    jobs=[(a,m) for m in months(start,end) for a in assets]
    with ThreadPoolExecutor(max_workers=4) as pool:
        failures=[]
        for i,err in enumerate(pool.map(validate,jobs),1):
            if err:
                print(err,flush=True)
                failures.append(err)
            if not i%12 or i==len(jobs):
                print(i,len(jobs),"errors",len(failures),flush=True)
    if failures:
        raise SystemExit(1)
