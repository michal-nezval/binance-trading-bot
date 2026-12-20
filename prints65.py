"""Verify public daily USDC prints and retain only minute aggregates and audit facts."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile
from datetime import date
import json
import time
import numpy as np
from history24_source import public,MAX
from intraday40 import circle,stamp
from capacity64 import OUT as PRIOR,ASSETS,lower_priority,read,digest,atomic,check,save_csv

OUT = Path("reports/prints65")
CACHE = Path("data/prints65")
SPEC = json.loads(Path("plan65.json").read_text())


def selection():
    check(digest(PRIOR/"events.csv")==json.loads((PRIOR/"result.json").read_text())["events"],"Changed events")
    keys = sorted({(r["decision"][:10],r["asset"]) for r in read("events.csv",PRIOR)
                   if r["quote"]=="USDC" and r["relative"]=="1"})
    check(len(keys)==41,"Incomplete event inventory")
    return keys


def side_value(token):
    if token in (b"True",b"true","True","true"):
        return 1.
    if token in (b"False",b"false","False","false"):
        return 0.
    raise ValueError("Invalid buyer-maker flag")


def aggregate(stream,day):
    start = stamp(day)
    units = 1000 if day>="2025-01-01" else 1
    amounts = np.zeros((1440,5))
    count,last,prior = 0,None,None
    while True:
        batch = stream.readlines(12_000_000)
        if not batch:
            break
        x = np.loadtxt(batch,delimiter=",",usecols=(0,1,2,3,4,5),converters={5:side_value},ndmin=2)
        ids,px,size,quote,ts,sell = x.T
        check(np.isfinite(x).all() and (px>0).all() and (size>0).all() and (quote>=0).all(),"Invalid trade")
        check((np.diff(ids)==1).all() and (last is None or ids[0]==last+1),"Trade id gap")
        check((np.diff(ts)>=0).all() and (prior is None or ts[0]>=prior),"Time reversal")
        index = ((ts.astype(np.int64)//units-start)//60000)
        check(index.min()>=0 and index.max()<1440,"Outside UTC day")
        np.testing.assert_allclose(quote,px*size,rtol=1e-10,atol=1.1e-8)
        for j,w in enumerate((size*(1-sell),quote*(1-sell),size*sell,quote*sell,None)):
            amounts[:,j] += np.bincount(index,weights=w,minlength=1440)
        count += len(x)
        last,prior = ids[-1],ts[-1]
    check(count>0,"No trades")
    return amounts


def verify(day,asset,amt):
    i = (int(day[8:])-1)*1440
    raw = circle(asset,day[:7])[i:i+1440]
    np.testing.assert_array_equal(amt[:,4],raw[:,6])
    np.testing.assert_allclose(amt[:,0]+amt[:,2],raw[:,4],atol=1e-8,rtol=1e-10)
    np.testing.assert_allclose(amt[:,1]+amt[:,3],raw[:,5],atol=1e-7,rtol=1e-10)
    np.testing.assert_allclose(amt[:,1],raw[:,7],atol=1e-7,rtol=1e-10)


def download(key):
    day,asset = key
    check(asset in ASSETS and date(2024,4,2)<=date.fromisoformat(day)<date(2026,12,1),"Invalid symbol-day")
    stem = f"{asset}USDC-trades-{day}"
    dest = CACHE/(stem+".npz")
    url = f"https://data.binance.vision/data/spot/daily/trades/{asset}USDC/{stem}.zip"
    if dest.exists():
        with np.load(dest,allow_pickle=False) as data:
            amt,sha,n = data["amounts"],data["sha"].item(),data["size"].item()
    else:
        for attempt in range(3):
            try:
                sig = public(url+".CHECKSUM",1024).decode("ascii").split()
                check(len(sig)==2 and sig[1].lstrip("*")==stem+".zip","Unexpected checksum")
                body = public(url,MAX)
                break
            except OSError as err:
                if attempt==2 or getattr(err,"code",None) in (403,404,429):
                    raise
                time.sleep(2**attempt)
        n,sha = len(body),sha256(body).hexdigest()
        check(sha==sig[0],"Bad official digest")
        with ZipFile(BytesIO(body)) as arc:
            check(arc.namelist()==[stem+".csv"] and arc.infolist()[0].file_size<=2_500_000_000,"Invalid ZIP")
            with arc.open(stem+".csv") as stream:
                amt = aggregate(stream,day)
        verify(day,asset,amt)
        with dest.with_suffix(".part").open("wb") as f:
            np.savez_compressed(f,amounts=amt,sha=sha,size=n)
        dest.with_suffix(".part").replace(dest)
    verify(day,asset,amt)
    return [day,asset,n,int(amt[:,4].sum()),sha,digest(dest)]


def main():
    lower_priority()
    OUT.mkdir(exist_ok=True,parents=True)
    CACHE.mkdir(exist_ok=True,parents=True)
    keys = selection()
    rows = []
    with ThreadPoolExecutor(2) as pool:
        for row in pool.map(download,keys):
            rows.append(row)
            print(len(rows),row[:4],flush=True)
    save_csv(OUT/"archives.csv","day asset bytes trades official_sha local_sha",rows)
    atomic(OUT/"manifest.json",json.dumps(dict(spec=SPEC,archives=digest(OUT/"archives.csv"),
        source=digest(Path(__file__)),events=digest(PRIOR/"events.csv")),indent=2))


if __name__=="__main__":
    main()
