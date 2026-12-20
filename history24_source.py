"""Bounded public Spot data downloads. No trading code or API credentials."""
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path
import shutil
import time
from urllib.request import urlopen
from zipfile import ZipFile

from quality24_fetch import ASSETS, file as sample

BASE = Path(__file__).resolve().parent
ROOT = BASE/"data/history24"
OUT = BASE/"reports/learning24/sources"
USDC_ROOT = BASE/"data/history32"
USDC_OUT = BASE/"reports/learning32/sources"


def directory(quote):
    if quote=="USDT":
        return ROOT
    if quote=="USDC":
        return USDC_ROOT
    raise ValueError("Invalid archive quote")


def output(quote):
    directory(quote)
    return OUT if quote=="USDT" else USDC_OUT

LIMIT = 400_000_000_000
# Existing data, prepared training sets, experiment outputs and filesystem overhead.
RESERVE = 50_000_000_000
PAYLOAD = LIMIT - RESERVE
MAX = 256_000_000
FLOOR = 40_000_000_000
START = date(2026,11,1)
LAST = date(2026,12,19)
EARLIEST = date(2025,6,28)
STOP = ROOT/"pause"


class Full(Exception):
    pass


def weeks():
    d = START
    while d<=LAST:
        yield [(d+timedelta(days=i)).isoformat() for i in range(7) if d+timedelta(days=i)<=LAST]
        d += timedelta(days=7)
    d = START
    while d>EARLIEST:
        first = max(EARLIEST,d-timedelta(days=7))
        yield [(first+timedelta(days=i)).isoformat() for i in range((d-first).days)]
        d = first


def usage(quote="USDT"):
    return sum(p.stat().st_size for p in directory(quote).rglob("*") if p.is_file())


def check_space(used, pending, free):
    if used+pending>PAYLOAD or free<pending+FLOOR:
        raise Full("Dosažen limit archivu nebo rezerva volného místa.")


def target(day,h,a,kind,*,quote="USDT"):
    if not EARLIEST<=date.fromisoformat(day)<=LAST or a not in ASSETS or not 0<=h<24:
        raise ValueError("Invalid date, hour or pair")
    folder = directory(quote)/day
    if kind in ("agg","raw"):
        dataset = "aggTrades" if kind=="agg" else "trades"
        return folder/f"{a}{quote}-{dataset}-{day}.zip"
    if kind not in ("trades","orderbook"):
        raise ValueError(kind)
    return folder/f"{a}{quote}-{h:02d}-{kind}.parquet"


def public(url,cap):
    with urlopen(url,timeout=45) as src:
        body = src.read(cap+1)
        if len(body)>cap or not body:
            raise ValueError("Unexpected response size")
        return body


def write(path,body):
    tmp = path.with_suffix(path.suffix+".part")
    try:
        tmp.write_bytes(body)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def get_zip(day,a,kind,*,quote="USDT"):
    if kind not in ("raw","agg"):
        raise ValueError(kind)
    dataset = "aggTrades" if kind=="agg" else "trades"
    p = target(day,0,a,kind,quote=quote)
    old = BASE/"data/flow25-archives"/p.name
    if old.exists() and old.with_suffix(".zip.CHECKSUM").exists():
        return old.read_bytes(),old.with_suffix(".zip.CHECKSUM").read_bytes()
    url = f"https://data.binance.vision/data/spot/daily/{dataset}/{a}{quote}/{p.name}"
    sig = public(url+".CHECKSUM",1024)
    return public(url,MAX),sig


def aggregate(day,a,kind="agg",*,payload=None,quote="USDT"):
    p = target(day,0,a,kind,quote=quote)
    p.parent.mkdir(parents=True,exist_ok=True)
    checksum = p.with_suffix(".zip.CHECKSUM")
    if not (p.exists() and checksum.exists()):
        body,sig = payload if payload is not None else get_zip(day,a,kind,quote=quote)
        if len(body)>MAX or sha256(body).hexdigest()!=sig.decode("ascii").split()[0]:
            raise ValueError("Invalid Binance checksum")
        write(p,body)
        write(checksum,sig)
    digest = sha256(p.read_bytes()).hexdigest()
    if digest!=checksum.read_text(encoding="ascii").split()[0]:
        raise ValueError(f"Binance checksum mismatch {p.name}")
    with ZipFile(p) as arc:
        if arc.namelist()!=[p.stem+".csv"] or arc.infolist()[0].file_size>2_500_000_000:
            raise ValueError("Unexpected ZIP content")
    return p,digest


def get_hour(day,h,a,kind,*,request=None,quote="USDT"):
    target(day,h,a,kind,quote=quote)
    if kind not in ("trades","orderbook"):
        raise ValueError("Invalid hourly dataset")
    if quote=="USDT":
        old = BASE/sample(day,h,a,kind)
        if old.exists():
            return old.read_bytes()
    url = f"https://api.cryptohftdata.com/download?file=binance_spot/{day}/{h:02d}/{a}{quote}_{kind}.parquet"
    return (request or public)(url,MAX)


def parquet(day,h,a,kind,*,payload=None,quote="USDT"):
    p = target(day,h,a,kind,quote=quote)
    if p.exists():
        return p
    p.parent.mkdir(parents=True,exist_ok=True)
    body = payload if payload is not None else get_hour(day,h,a,kind,quote=quote)
    if body.startswith(bytes.fromhex("28b52ffd")):
        import zstandard
        from io import BytesIO
        with zstandard.ZstdDecompressor(max_window_size=128*1024**2).stream_reader(BytesIO(body)) as reader:
            body = reader.read(MAX+1)
    if len(body)>MAX or not body.startswith(b"PAR1") or not body.endswith(b"PAR1"):
        raise ValueError("Invalid hourly Parquet")
    write(p,body)
    return p


def pilot():
    from paper_runner import single_instance
    from regime25_archive import lower_priority
    lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    with single_instance(ROOT/"worker.lock") as acquired:
        if not acquired or STOP.exists():
            return
        for day in next(weeks()):
            for a in ASSETS:
                if STOP.exists():
                    return
                check_space(usage(),MAX+1024,shutil.disk_usage(ROOT).free)
                try:
                    p,digest = aggregate(day,a)
                    print(p.name,p.stat().st_size,digest[:12],flush=True)
                except (ValueError,OSError) as exc:
                    print(day,a,str(exc),flush=True)
                time.sleep(.25)


if __name__=="__main__":
    pilot()
