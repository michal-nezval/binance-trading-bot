"""Fill the nine days after the last monthly USDT file using verified public spot candles."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from zipfile import ZipFile
import numpy as np
import minute_spot
import source110 as s
from usdc28 import verify
from source110 import m

CACHE=m.BASE/"data/tail161"
DAYS=tuple(f"2026-12-{i:02d}" for i in range(1,10))


def one(day,asset,online=False):
    m.check(day in DAYS and asset in m.ASSETS,"Bad clock")
    symbol=asset+"USDT"
    path=CACHE/f"{symbol}-1m-{day}.zip"
    sig=path.with_suffix(".zip.CHECKSUM")
    url=f"https://data.binance.vision/data/spot/daily/klines/{symbol}/1m/"+path.name
    m.check(online or (path.exists() and sig.exists()),"Missing local candles")
    body=path.read_bytes() if path.exists() else s.request(url,1000000)
    checksum=sig.read_bytes() if sig.exists() else s.request(url+".CHECKSUM",1024)
    sha=verify(body,checksum,path.name)
    with ZipFile(BytesIO(body)) as z:
        m.check(z.namelist()==[path.stem+".csv"] and z.infolist()[0].file_size<2000000,"Unexpected file")
        data=minute_spot.parse(z.read(path.stem+".csv"),m.stamp(day),m.stamp(day)+86400000)
    if online:
        if not path.exists():
            s.write(path,body)
        if not sig.exists():
            s.write(sig,checksum)
    return path.name,sha,data


def read(online=False):
    if online:
        CACHE.mkdir(exist_ok=True,parents=True)
    jobs=[(d,k) for d in DAYS for k in m.ASSETS]
    with ThreadPoolExecutor(4) as pool:
        rows=list(pool.map(lambda job:one(*job,online),jobs))
    return {n:h for n,h,x in rows},np.stack([x for n,h,x in rows]).reshape(9,8,1440,8).transpose(0,2,1,3)


if __name__=="__main__":
    print(len(read(True)[0]))
