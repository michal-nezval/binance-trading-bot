"""Time-stamped USDC proposals. Only public, closed market data. No order API."""
import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import numpy as np
from market import STEP,stamp,utc,get
from intraday40 import DAY,ASSETS,LAST,PLAN,aggregate,indicators
from freeze86 import score,FILES,FIELDS,OUT,digest,check,atomic
from minute_spot import parse

ROOT = Path("data/forward86")
FROZEN = "ef15df5883100921b36c66347e26afdb5f9cf391a56baa5ce31c63e609dc08ac"
START = stamp("2026-12-21")
MINUTE = 60000
EXTRA = {
    "periodic27_data.py":"18c02f8ec1eb16ef75c35c3f58e51e6ed86a9c75b786d42d62dca7e0e02eeb3e",
    "market.py":"a7b2628ecbfc3b63e679587ad197b57f1fe6ff0258adbb2e5e80754fba5a4d09",
    "intraday40.py":"38e05926832b5e109dc58591e647cb4ff70e5898db5d225a8109e0694bf2122c",
    "minute_spot.py":"3f8158a0c66e5fdb5d9958b9795c06a2077520eb50096a5917542a8d04de39e9",
    "tape71.py":"d746f15dd6fb8c856ed748b334a2630420bf5c3c3fc525f00006552299a69927"
}


def load():
    import lightgbm as lgb
    path = OUT/"frozen.json"
    check(digest(path)==FROZEN,"Unexpected frozen manifest")
    meta = json.loads(path.read_text())
    for f,h in {**meta["sha"],**EXTRA}.items():
        check(digest(Path(f))==h,"Changed source "+f)
    check(lgb.__version__==meta["version"] and list(FIELDS)==meta["fields"] and stamp(meta["start_utc"])==START,
          "Changed model context")
    return (*(lgb.Booster(model_file=str(f)) for f in FILES),np.array(meta["means"]))


def features(bars,first=0):
    base = indicators(bars)
    slots = np.arange(first,first+len(base))
    check(0<=first and slots[-1]<LAST,"Bad session")
    remain = np.broadcast_to((1-slots/96)[:,None,None],base.shape[:-1]+(1,)).astype(np.float32)
    return np.concatenate([base,remain,np.ones_like(remain)],axis=2)[None]


def decision(panel,i,models):
    first = max(0,i-4)
    check(panel.shape==(len(ASSETS),(96+i-first)*15,8),"Wrong lookback")
    bars,_ = aggregate(panel)
    x = features(bars,first)
    values = score(x,*models)[0,-1]
    return values,sha256(x.tobytes()).hexdigest()


def pick(values):
    check(values.shape==(len(ASSETS),) and np.isfinite(values).all(),"Bad forecast")
    return ASSETS[values.argmax()] if values.max()>30. else ""


def database(path=None):
    if path is None:
        ROOT.mkdir(parents=True,exist_ok=True)
        path = ROOT/"decisions.sqlite3"
    db = sqlite3.connect(path,timeout=10)
    db.execute("""create table if not exists decisions(
        at integer primary key, received integer not null, saved integer not null,
        version text not null, features text not null, scores text not null, candidate text not null,
        check(at%900000=0 and received>=at and saved>=received and saved<at+60000))""")
    return db


def record(db,at,received,saved,values,signature):
    check(at>=START and at%STEP==0 and at%DAY//STEP<LAST,"Invalid decision slot")
    check(at<=received<=saved<at+MINUTE,"Decision expired")
    with db:
        db.execute("insert into decisions values(?,?,?,?,?,?,?)",
                   (at,received,saved,FROZEN,signature,json.dumps(values.tolist(),allow_nan=False),pick(values)))


def server_time():
    before = int(time.time()*1000)
    value = int(get("time")["serverTime"])
    after = int(time.time()*1000)
    check(before-2000<=value<=after+2000 and after-before<10000,"Clock mismatch")
    return value


def minute_rows(rows,start,stop):
    check(len(rows)==(stop-start)//MINUTE and all(len(r)==12 for r in rows),"Missing minute data")
    data = "\n".join(",".join(map(str,row)) for row in rows).encode("ascii")
    return parse(data,start,stop)


def latest(asset,start,stop,cache):
    end,old = cache.get(asset,(start,None))
    parts = []
    if old is not None and end-len(old)*MINUTE<=start<end<=stop:
        parts.append(old[len(old)-(end-start)//MINUTE:])
    else:
        end = start
    while end<stop:
        until = min(stop,end+1000*MINUTE)
        raw = get("klines",symbol=asset+"USDC",interval="1m",startTime=end,endTime=until-1,
                  limit=(until-end)//MINUTE)
        parts.append(minute_rows(raw,end,until))
        end = until
    return np.concatenate(parts)


def observe(db,models,cache):
    clock = server_time()
    at = clock//STEP*STEP
    i = at%DAY//STEP
    if i>=LAST or db.execute("select 1 from decisions where at=?",(at,)).fetchone():
        return None
    if at>=START and clock>=at+MINUTE:
        return None
    check(clock>=at+2000,"Wait for closed candles")
    start = at-(96+min(i,4))*STEP
    with ThreadPoolExecutor(4) as pool:
        panel = np.stack(list(pool.map(lambda a:latest(a,start,at,cache),ASSETS)))
    values,signature = decision(panel,i,models)
    cache.update({a:(at,rows) for a,rows in zip(ASSETS,panel)})
    received = server_time()
    saved = max(received,int(time.time()*1000))
    if at>=START:
        check(saved<at+MINUTE-1000,"Insufficient time to record signal")
        record(db,at,received,saved,values,signature)
    return dict(at=at,saved=saved,preview=at<START,candidate=pick(values),scores=values.tolist(),
                features=signature,version=FROZEN)
