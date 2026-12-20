"""Reacquire the verified daily inputs of 65 and retain compressed originals for reuse."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha256
import json
import shutil
import time
from prints65 import OUT as SOURCE,read,selection,digest,check,lower_priority
from history24_source import BASE,MAX,public,write,check_space,usage

ROOT = BASE/"data/flow25-archives"
OUT = Path("reports/sequence67")
SPEC = json.loads(Path("plan67.json").read_text())


def inventory():
    check(digest(SOURCE/"archives.csv")==json.loads((SOURCE/"manifest.json").read_text())["archives"],
          "Changed source evidence")
    rows = read("archives.csv",SOURCE)
    check([(r["day"],r["asset"]) for r in rows]==selection(),"Changed archive set")
    return rows


def target(r):
    return ROOT/(r["asset"]+"USDC-trades-"+r["day"]+".zip")


def fetch(r):
    p = target(r)
    sig = p.with_suffix(".zip.CHECKSUM")
    expected = r["official_sha"]
    if not p.exists():
        url = f'https://data.binance.vision/data/spot/daily/trades/{r["asset"]}USDC/{p.name}'
        for i in range(3):
            try:
                body = public(url,min(MAX,int(r["bytes"])))
                break
            except OSError as e:
                if i==2 or getattr(e,"code",None) in (403,404,429):
                    raise
                time.sleep(2**i)
        check(sha256(body).hexdigest()==expected,"Changed official file")
        write(p,body)
    check(p.stat().st_size==int(r["bytes"]) and digest(p)==expected,"Incorrect local archive")
    if not sig.exists():
        write(sig,f"{expected}  {p.name}\n".encode("ascii"))
    check(sig.read_text(encoding="ascii").split()[0]==expected,"Local checksum mismatch")
    return p.name


if __name__=="__main__":
    lower_priority()
    rows = inventory()
    ROOT.mkdir(exist_ok=True,parents=True)
    check_space(usage()+usage("USDC"),sum(int(r["bytes"]) for r in rows),shutil.disk_usage(ROOT).free)
    with ThreadPoolExecutor(2) as pool:
        for i,name in enumerate(pool.map(fetch,rows),1):
            print(i,name,flush=True)
