"""Public Tardis Binance Spot monthly samples. No credentials or trading APIs."""
from datetime import date
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import gzip
import io
import json
import shutil
import time

from history24_source import ASSETS, BASE, EARLIEST, LAST, FLOOR, write
from market import stamp


ROOT = BASE/"data/anchor32"
MONTHS = tuple(f"{y}-{m:02d}-01" for y in range(EARLIEST.year,LAST.year+1)
               for m in range(1,13) if EARLIEST<=date(y,m,1)<=LAST)
SYMBOLS = tuple(a+"USDC" for a in ASSETS)
FIELDS = ["exchange","symbol","timestamp","local_timestamp"] + [
    f"{side}[{i}].{key}" for i in range(5) for side in ("asks","bids") for key in ("price","amount")]


def seeds(day):
    if day not in MONTHS:
        raise ValueError("Only public monthly samples")
    filters = [{"channel":"depthSnapshot","symbols":[s.lower() for s in SYMBOLS]}]
    query = urlencode({"from":day,"filters":json.dumps(filters,separators=(",",":"))})
    req = Request("https://api.tardis.dev/v1/data-feeds/binance?"+query,headers={"Accept-Encoding":"gzip"})
    with urlopen(req, timeout=35) as response:
        src = gzip.GzipFile(fileobj=response) if response.headers.get("Content-Encoding")=="gzip" else response
        data = src.read(4_000_001)
        if not data or len(data)>4_000_000:
            raise ValueError("Invalid snapshot response size")
    for line in data.splitlines():
        if not line.strip():
            continue
        ts,body = line.split(b" ",1)
        packet = json.loads(body)
        if (not ts.startswith((day+"T00:00:").encode()) or packet.get("generated") is not True
                or packet["stream"] not in [s.lower()+"@depthSnapshot" for s in SYMBOLS]):
            raise ValueError("Unexpected sample")
    return data


def reference(day,symbol):
    if day not in MONTHS or symbol not in SYMBOLS:
        raise ValueError("Invalid public reference")
    url = "https://datasets.tardis.dev/v1/binance/book_snapshot_5/"+day.replace("-","/")+"/"+symbol+".csv.gz"
    start = stamp(day)*1000
    buf = io.BytesIO()
    with urlopen(url,timeout=45) as src, gzip.GzipFile(fileobj=src) as gz, gzip.GzipFile(
            fileobj=buf,mode="wb",mtime=0,compresslevel=2) as dst:
        header = gz.readline(1024)
        if header.decode("ascii").strip().split(",") != FIELDS:
            raise ValueError("Unexpected reference fields")
        dst.write(header)
        for i in range(200_000):
            line = gz.readline(4096)
            if not line or len(line)>=4096:
                raise ValueError("Short or invalid reference")
            exchange,pair,_,local,_ = line.split(b",",4)
            if exchange!=b"binance" or pair!=symbol.encode() or int(local)<start:
                raise ValueError("Unexpected reference identity")
            dst.write(line)
            # Keep one row past the last cutoff to verify coverage of the sample.
            if int(local)>=start+7_205_000_000:
                break
        else:
            raise ValueError("Reference too large")
    return buf.getvalue()


def fetch(with_references=False):
    ROOT.mkdir(exist_ok=True,parents=True)
    if shutil.disk_usage(ROOT).free < FLOOR + 1_000_000_000:
        raise RuntimeError("Not enough disk reserve")
    for day in MONTHS:
        dest = ROOT/(day+".ndjson")
        if not dest.exists():
            write(dest,seeds(day))
            print(day,dest.stat().st_size,flush=True)
            time.sleep(.6)
    if with_references:
        for day in MONTHS:
            for symbol in SYMBOLS:
                dest = ROOT/(day+"-"+symbol+".csv.gz")
                if not dest.exists():
                    write(dest,reference(day,symbol))
                    time.sleep(.5)
            print(day,"references",flush=True)


if __name__=="__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--references",action="store_true")
    fetch(parser.parse_args().references)
