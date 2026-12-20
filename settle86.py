"""Reconcile recorded proposals with official daily spot files after publication."""
from contextlib import closing
from io import BytesIO
import json
import shutil
from zipfile import ZipFile
import numpy as np
from observe86 import (ROOT,OUT,FROZEN,START,DAY,STEP,MINUTE,PLAN,LAST,ASSETS,aggregate,features,score,
                       pick,sha256,stamp,utc,digest,database,atomic,check,parse)
from history24_source import public,write,MAX,FLOOR
from prints81 import Account,compress,execute,tape,rates,TRADE,save_csv

ARCHIVE = ROOT/"archive"
RESULTS = ROOT/"days"
INITIAL = PLAN["initial_cash"]


def archive(day,asset,kind):
    check(asset in ASSETS and kind in ("klines","trades") and stamp(day)>=START-DAY,"Invalid source")
    symbol = asset+"USDC"
    interval = "/1m" if kind=="klines" else ""
    name = symbol+("-1m-" if interval else "-trades-")+day+".zip"
    url = f"https://data.binance.vision/data/spot/daily/{kind}/{symbol}{interval}/{name}"
    ARCHIVE.mkdir(exist_ok=True,parents=True)
    path = ARCHIVE/name
    sig = path.with_suffix(".zip.CHECKSUM")
    checksum = sig.read_bytes() if sig.exists() else public(url+".CHECKSUM",1024)
    h,member = checksum.decode("ascii").split()
    check(member.lstrip("*")==name and len(h)==64,"Bad checksum header")
    cap = 2_000_000 if interval else MAX
    if not path.exists():
        body = public(url,cap)
        used = sum(f.stat().st_size for f in ARCHIVE.iterdir() if f.is_file())
        check(used+len(body)+len(checksum)<=2_000_000_000 and shutil.disk_usage(ROOT).free>FLOOR+len(body),
              "Forward data limit")
        check(sha256(body).hexdigest()==h,"Bad official hash")
        write(path,body)
    check(path.stat().st_size<=cap and digest(path)==h,"Changed source")
    with ZipFile(path) as z:
        check(z.namelist()==[path.stem+".csv"] and z.infolist()[0].file_size<=(10_000_000 if interval else 2_500_000_000),
              "Unexpected spot file")
    if not sig.exists():
        write(sig,checksum)
    return dict(path=str(path),sha=h,day=day,asset=asset)


def candles(t,asset,hashes):
    source = archive(utc(t)[:10],asset,"klines")
    hashes[source["path"]] = source["sha"]
    with ZipFile(source["path"]) as z:
        return parse(z.read(z.namelist()[0]),t,t+DAY)


def reconcile(day,records,raw,models):
    check(raw.shape==(len(ASSETS),2880,8),"Wrong market shape")
    bars,_ = aggregate(raw)
    x = features(bars[:96+LAST-1])
    predictions = score(x,*models)[0]
    live = np.zeros_like(predictions)
    log = []
    seen = set()
    for at,received,saved,version,signature,payload,candidate in records:
        i = (at-day)//STEP
        check(version==FROZEN and 0<=i<LAST and i not in seen and at==day+i*STEP and at<=received<=saved<at+MINUTE,
              "Invalid proposal record")
        seen.add(i)
        values = np.asarray(json.loads(payload))
        check(pick(values)==candidate,"Invalid choice")
        equal = sha256(x[:,max(0,i-4):i+1].tobytes()).hexdigest()==signature
        same = np.array_equal(predictions[i],values)
        # Never backfill or change the submitted decision based on final archived candles.
        if candidate:
            live[i,ASSETS.index(candidate)] = values.max()
        log.append(dict(at=at,inputs=equal,forecasts=same,candidate=candidate,archive=pick(predictions[i]),
                        latency_ms=saved-at))
    gaps = [utc(day+i*STEP) for i in range(LAST) if i not in seen]
    return live,log,gaps


def simulate(day,signals,cache,scenario,prior):
    acc = Account("USDC",scenario)
    for field in ("cash","peak","dd","halt"):
        if prior:
            setattr(acc,field,prior[field])
    details = []
    def order(_,a,i,budget,s,mark):
        value = execute(cache[a],i,budget,s)
        if value is None:
            return None
        trade,info = value
        details.append(info)
        return trade
    acc.day(day,signals,None,order=order)
    return dict(cash=acc.cash,peak=acc.peak,dd=acc.dd,halt=acc.halt,net=acc.days[day],
                missed=acc.missed,partial=acc.partial,unfinished=acc.unfinished,
                trades=[dict(zip(TRADE.split(),r)) for r in acc.trades],details=details)


def settlement(day,previous,records,models):
    hashes = {}
    raw = np.stack([np.concatenate([candles(t,a,hashes) for t in (day-DAY,day)]) for a in ASSETS])
    signals,log,gaps = reconcile(day,records,raw,models)
    cache = {}
    for a in np.flatnonzero(signals.max(0)>0):
        source = archive(utc(day)[:10],ASSETS[a],"trades")
        hashes[source["path"]] = source["sha"]
        current = raw[a,1440:]
        cache[a] = current[:,3],compress(tape(source,current),np.flatnonzero(signals[:,a]>0))
    accounts = {s:simulate(day,signals,cache,s,previous.get("accounts",{}).get(s)) for s in PLAN["scenarios"]}
    _,_,buy,sell = rates("normal")
    basis = previous.get("btc_entry",float(raw[ASSETS.index("BTC"),1440,0]))
    mark = float(raw[ASSETS.index("BTC"),-1,3])
    return dict(day=day,version=FROZEN,gaps=gaps,observations=log,accounts=accounts,
                mismatch=sum(not (v["inputs"] and v["forecasts"]) for v in log),files=hashes,
                btc_entry=basis,btc_close=mark,btc_value=INITIAL*mark*sell/(basis*buy),cash_value=INITIAL)


def day_path(day):
    return RESULTS/(utc(day)[:10]+".json")


def history():
    rows = []
    prior = FROZEN
    for path in sorted(RESULTS.glob("*.json")):
        day = START+len(rows)*DAY
        row = json.loads(path.read_text(encoding="utf8"))
        check(path==day_path(day) and row["day"]==day and row["version"]==FROZEN and row["previous"]==prior,
              "Nonconsecutive account history")
        rows.append(row)
        prior = digest(path)
    return rows


def export(rows):
    days,trades = [],[]
    for r in rows:
        for s,a in r["accounts"].items():
            days.append([utc(r["day"])[:10],s,len(r["observations"]),len(r["gaps"]),r["mismatch"],
                         len(a["trades"]),a["net"],a["cash"],a["dd"]*100,a["halt"],r["btc_value"],r["cash_value"]])
            trades.extend([[v[k] for k in TRADE.split()] for v in a["trades"]])
    save_csv(OUT/"days.csv","day scenario recorded missing mismatch trades daily_net equity dd_pct halt btc_usdc cash",days)
    save_csv(OUT/"trades.csv",TRADE,trades)


def settle(now,models):
    RESULTS.mkdir(exist_ok=True,parents=True)
    rows = history()
    day = START+DAY*len(rows)
    if now<day+DAY:
        export(rows)
        return "current"
    with closing(database()) as db:
        records = db.execute("select * from decisions where at>=? and at<? order by at",(day,day+DAY)).fetchall()
    row = settlement(day,rows[-1] if rows else {},records,models)
    row["previous"] = digest(day_path(day-DAY)) if rows else FROZEN
    check(not day_path(day).exists(),"Day already settled")
    atomic(day_path(day),json.dumps(row,allow_nan=False,indent=2))
    export(rows+[row])
    return "settled "+utc(day)[:10]
