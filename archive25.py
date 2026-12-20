"""Checked Binance spot trades and second candles for the fixed L2 sessions."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import time
from urllib.request import urlopen
from zipfile import ZipFile

from ws_basket_replay import DATE,SPAN
from ws_bounce import DAYS,FRESH,MARKETS,MINUTES
from ws_paper import ASSETS

ROOT=Path("data/flow25-archives")
JOBS=[(d,MARKETS,MINUTES) for d in FRESH+DAYS]+[(DATE,ASSETS,SPAN)]
EXTRA=tuple(f"2026-{m:02d}-01" for m in range(1,6))
REGIME_CHECK=tuple(f"2025-{m:02d}-01" for m in range(1,13,2))


def paths(asset,day):
    assets=MARKETS if day in EXTRA+REGIME_CHECK else next(markets for d,markets,_ in JOBS if d==day)
    if asset not in ASSETS:
        raise ValueError(asset)
    pair=asset+"USDT"
    trades=asset in assets
    folder=f"aggTrades/{pair}" if trades else f"klines/{pair}/1s"
    name=f"{pair}-{'aggTrades' if trades else '1s'}-{day}.zip"
    return ROOT/name,"https://data.binance.vision/data/spot/daily/"+folder+"/"+name


def fetch(url,cap):
    for i in range(3):
        try:
            with urlopen(url,timeout=45) as source:
                body=source.read(cap+1)
            if len(body)>cap:
                raise ValueError("Exceeded size cap")
            return body
        except OSError:
            if i==2:
                raise
            time.sleep(2**i)


def checked(asset,day,download=False):
    path,url=paths(asset,day)
    sig=path.with_suffix(".zip.CHECKSUM")
    if download and not (path.exists() and sig.exists()):
        checksum=fetch(url+".CHECKSUM",512)
        body=fetch(url,100_000_000)
        if sha256(body).hexdigest()!=checksum.decode('ascii').split()[0]:
            raise ValueError("Checksum mismatch "+path.name)
        ROOT.mkdir(exist_ok=True,parents=True)
        temp=path.with_suffix(".part")
        temp.write_bytes(body)
        temp.replace(path)
        sig.write_bytes(checksum)
    if sha256(path.read_bytes()).hexdigest()!=sig.read_text(encoding="ascii").split()[0]:
        raise ValueError("Corrupt "+path.name)
    with ZipFile(path) as archive:
        if archive.namelist()!=[path.stem+".csv"]:
            raise ValueError(path.name)
    return path


def download(job):
    try:
        p=checked(*job,download=True)
        print(p.name,p.stat().st_size,flush=True)
        return True
    except (OSError,ValueError) as e:
        print(job,str(e),flush=True)
        return False


if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        success=list(pool.map(download,[(a,d) for d,_,_ in JOBS for a in ASSETS]))
    print(sum(success),"of",len(success))
    raise SystemExit(0 if all(success) else 1)
