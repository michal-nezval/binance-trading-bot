"""Historical public USD-M premium index candles for analysis of spot entries only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
from io import BytesIO,StringIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from daily_policy import SYMBOLS
from market import STEP,stamp
from report import save_csv
from spot_archive import months,following,fetch

ROOT=Path("data/premium")
OUT=Path("reports/daily/premium")
BASE="https://data.binance.vision/data/futures/um/monthly/premiumIndexKlines/"
ASSETS=("BTC",*SYMBOLS)
MONTHS=tuple(months("2021-12","2026-12"))


def decode(raw,start,end):
    rows=list(csv.reader(StringIO(raw.decode("utf-8-sig"))))
    if rows and rows[0][0].lower() in ("open_time","open time","opentime"):
        rows=rows[1:]
    a=np.full((4,(end-start)//STEP),np.nan)
    last=start-STEP
    for r in rows:
        t,stop=int(r[0]),int(r[6])
        if not (last<t<end and t>=start and (t-start)%STEP==0 and stop==t+STEP-1):
            raise ValueError(f"Bad premium timestamp {t} {stop}")
        op,hi,lo,cl=map(float,r[1:5])
        if not (np.isfinite((op,hi,lo,cl)).all() and lo<=min(op,cl)<=max(op,cl)<=hi):
            raise ValueError("Invalid premium index OHLC")
        a[:,(t-start)//STEP]=(op,hi,lo,cl)
        last=t
    if not rows:
        raise ValueError("Empty premium archive")
    return a


def read(asset,month,online=False):
    if asset not in ASSETS or month not in MONTHS:
        raise ValueError("Invalid premium archive selection")
    pair=asset+"USDT"
    name=f"{pair}-15m-{month}.zip"
    path,sig=ROOT/name,ROOT/(name+".CHECKSUM")
    if online and not (path.exists() and sig.exists()):
        url=f"{BASE}{pair}/15m/{name}"
        checksum=fetch(url+".CHECKSUM")
        raw=fetch(url)
        if sha256(raw).hexdigest()!=checksum.decode().split()[0]:
            raise ValueError("Unexpected checksum for "+name)
        path.write_bytes(raw)
        sig.write_bytes(checksum)
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=sig.read_text().split()[0]:
        raise ValueError("Corrupt premium archive "+name)
    with ZipFile(BytesIO(raw)) as z:
        content=z.read(name[:-3]+"csv")
    return decode(content,stamp(month+"-01"),stamp(following(month)+"-01"))


def panel(online=False):
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    jobs=[(s,m) for m in MONTHS for s in ASSETS]
    samples={s:[] for s in ASSETS}
    checks=[]
    def job(args):
        return read(*args,online)
    with ThreadPoolExecutor(max_workers=5) as pool:
        for i,((asset,m),arr) in enumerate(zip(jobs,pool.map(job,jobs),strict=True),1):
            valid=np.isfinite(arr[3])
            samples[asset].append(arr)
            checks.append([asset,m,int(valid.sum()),int((~valid).sum()),int((arr[3]==0).sum()),
                           float(np.nanmin(arr[2])),float(np.nanmax(arr[1]))])
            if online and i%50==0:
                print(i,len(jobs),m,flush=True)
    save_csv(OUT/"archives.csv","asset month valid missing zero low high",checks)
    return np.stack([np.concatenate(samples[s],axis=1) for s in ASSETS],axis=1)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    a=panel(parser.parse_args().download)
    print(a.shape,"Missing bars",np.isnan(a[3]).sum())
