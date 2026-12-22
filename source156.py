"""Download verified candles and only the transaction days selected by the frozen signal."""
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from io import BytesIO
from zipfile import ZipFile
from datetime import datetime,timezone
import json
import shutil
import numpy as np
import usdc28
import minute_spot
import shocks103
import breadth132
from inventory156 import m,s,spot,ROOT,CACHE,LIMIT

LOCK=Lock()
LOAD=lambda file:json.loads(file.read_text())
MONTHS={"USDC":["2024-03"],"USDT":list(spot.months("2021-01","2022-01"))}


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan156.json","inventory156.py","source156.py",
        "reports/early156/months.json","spot_archive.py","usdc28.py","minute_spot.py","shocks103.py",
        "breadth132.py","source110.py","plan105.json","market92.py","history24_source.py")}


def archive(symbol,date,kind,online=False):
    m.check(symbol[:-4] in m.ASSETS and symbol[-4:] in MONTHS and date[:7] in MONTHS[symbol[-4:]]
            and kind in ("trades","1m") and len(date)==(7 if kind=="1m" else 10),"Unknown archive")
    path=CACHE/f"{symbol}-{kind}-{date}.zip"
    sig=path.with_suffix(".zip.CHECKSUM")
    route=f"daily/trades/{symbol}/" if kind=="trades" else f"monthly/klines/{symbol}/1m/"
    url="https://data.binance.vision/data/spot/"+route+path.name
    if not online:
        m.check(path.exists() and sig.exists(),"Missing "+path.name)
    checksum=sig.read_bytes() if sig.exists() else s.request(url+".CHECKSUM",1024)
    data=path.read_bytes() if path.exists() else s.request(url,s.MAX if kind=="trades" else usdc28.LIMIT)
    sha=usdc28.verify(data,checksum,path.name)
    with ZipFile(BytesIO(data)) as z:
        m.check(z.namelist()==[path.stem+".csv"] and z.infolist()[0].file_size<=(2500000000 if kind=="trades"
                else usdc28.LIMIT),"Unexpected archive")
        body=z.read(path.stem+".csv") if kind=="1m" else None
    if online and (not path.exists() or not sig.exists()):
        with LOCK:
            used=sum(p.stat().st_size for p in CACHE.iterdir() if p.is_file())
            m.check(used+len(data)+len(checksum)<LIMIT and shutil.disk_usage(CACHE).free>s.FLOOR+len(data),
                    "Storage ceiling")
            for dest,val in ((path,data),(sig,checksum)):
                if not dest.exists():
                    s.write(dest,val)
    return dict(name=path.name,sha=sha,size=len(data)),body


def bars(symbol,month,online=False):
    row,body=archive(symbol,month,"1m",online)
    start=m.stamp(month+"-01")
    stop=m.stamp(spot.following(month)+"-01")
    first=int(body.split(b",",1)[0])
    m.check(start<=first<stop and first%60000==0,"Invalid first candle")
    if symbol.endswith("USDT"):
        m.check(first==start,"Unexpected 2021 coverage")
    raw=minute_spot.parse(body,first,stop)
    result=np.full(((stop-start)//60000,8),np.nan)
    result[(first-start)//60000:]=raw
    return dict(**row,first=datetime.fromtimestamp(first/1000,timezone.utc).isoformat()),result.reshape(-1,1440,8)


def panel(quote,month,online=False):
    with ThreadPoolExecutor(4) as pool:
        data=list(pool.map(lambda a:bars(a+quote,month,online),m.ASSETS))
    return [r for r,x in data],np.stack([x for r,x in data],axis=2)


def select(x):
    primary=shocks103.detect(x)
    other=breadth132.pick(x).get("broad3")
    result=(primary["immediate"],primary["asset"]) if primary else None
    m.check(result==(other[:2] if other else None),"Changed signal")
    return result


def signals(online=False):
    sources=[]
    events=[]
    calendar={}
    for quote,months in MONTHS.items():
        calendar[quote]={}
        for month in months:
            records,days=panel(quote,month,online)
            sources.extend(records)
            for i,x in enumerate(days,1):
                day=f"{month}-{i:02d}"
                state="complete"
                if m.stamp(day) in minute_spot.EXCLUDED:
                    m.check(np.isnan(x).all(),"Missing quarantine")
                    state="quarantine"
                elif not np.isfinite(x).all():
                    m.check(quote=="USDC","Nonfinite reference")
                    state="partial"
                calendar[quote][day]=state
                if state=="complete":
                    event=select(x)
                    if event:
                        events.append((quote,day,*event))
            print(month,len(events),flush=True)
    return sources,calendar,events


def run():
    code=version()
    inventory=LOAD(ROOT/"months.json")
    m.check(inventory["code"]==code["inventory156.py"] and
            all(set(months)<=set(inventory["common"][q]) for q,months in MONTHS.items()),"Bad coverage")
    CACHE.mkdir(exist_ok=True,parents=True)
    sources,calendar,events=signals(True)
    m.atomic(ROOT/"signals.json",json.dumps(dict(code=code,calendar=calendar,sources=sources,
                                                 events=events),indent=2))
    print("first days",[(q,next(d for d,v in days.items() if v=="complete")) for q,days in calendar.items()])
    files=[]
    with ThreadPoolExecutor(4) as pool:
        jobs=[(asset+quote,day,"trades",True) for quote,day,t,asset in events]
        for record,_ in pool.map(lambda args:archive(*args),jobs):
            files.append(record)
            if len(files)%10==0:
                print(len(files),len(jobs),sum(r["size"] for r in files),flush=True)
    m.check(code==version(),"Source drift")
    m.atomic(ROOT/"archives.json",json.dumps(dict(source=m.digest(ROOT/"signals.json"),records=files),indent=2))
    print(len(files),sum(r["size"] for r in files),flush=True)


if __name__=="__main__":
    m.lower_priority()
    run()
