"""Bounded public Binance Spot L2 sample, independent of all trading processes."""
from pathlib import Path
from urllib.request import urlopen
import time

ROOT = Path("data/quality24")
ASSETS = ("ADA","LINK","DOGE","SOL","XRP","BNB","ETH","BTC")
JOBS = [(d,h,a) for d,h in [("2026-11-17",12),("2026-11-17",13),("2026-11-01",0)]
        for a in ASSETS] + [(day,h,a) for day,h in [
            ("2025-07-17",12),("2025-07-17",0),("2025-12-17",12),
            ("2026-03-17",12),("2026-06-17",12),("2026-09-17",12),
            ("2026-12-17",12)] for a in ("ADA","BTC")]
MAX = 96*1024**2


def file(day,hour,asset,kind="orderbook"):
    if kind not in ("trades","orderbook"):
        raise ValueError("Unexpected dataset")
    suffix = "-trades" if kind=="trades" else ""
    return ROOT / f"{day}-{hour:02d}-{asset}USDT{suffix}.parquet"


def fetch(job,kind="orderbook"):
    day,hour,asset = job
    path = file(*job,kind)
    if path.exists():
        return path.stat().st_size
    url = ("https://api.cryptohftdata.com/download?file=binance_spot/"
           f"{day}/{hour:02d}/{asset}USDT_{kind}.parquet")
    tmp = path.with_suffix(".part")
    try:
        with urlopen(url,timeout=30) as source, tmp.open("wb") as target:
            while chunk := source.read(1024**2):
                if target.tell()+len(chunk)>MAX:
                    raise ValueError("Exceeded hourly limit")
                target.write(chunk)
        with tmp.open("rb") as f:
            compressed = f.read(4) == bytes.fromhex("28b52ffd")
        if compressed:
            from zstandard import ZstdDecompressor, ZstdError
            try:
                with tmp.open("rb") as src, ZstdDecompressor(max_window_size=128*1024**2).stream_reader(src) as stream:
                    body = stream.read(256*1024**2+1)
            except ZstdError as exc:
                raise ValueError(str(exc)) from exc
            if len(body)>256*1024**2:
                raise ValueError("Exceeded decompression limit")
            tmp.write_bytes(body)
        with tmp.open("rb") as f:
            if f.read(4)!=b"PAR1" or f.seek(-4,2)<8 or f.read()!=b"PAR1":
                raise ValueError("Invalid Parquet")
        tmp.replace(path)
        return path.stat().st_size
    finally:
        tmp.unlink(missing_ok=True)


def main():
    ROOT.mkdir(exist_ok=True,parents=True)
    total = 0
    for job in JOBS:
        if file(*job).exists():
            total += file(*job).stat().st_size
            continue
        if total+MAX>1024**3:
            break
        try:
            n = fetch(job)
            total += n
            print(job,n,flush=True)
        except (OSError,ValueError) as err:
            print(job,err,flush=True)
        time.sleep(1.1)


if __name__ == "__main__":
    main()
