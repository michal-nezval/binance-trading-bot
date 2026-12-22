"""Reconcile signed-off observations after publication. Missing proposals stay missing."""
from contextlib import closing
from hashlib import sha256
import json
import shutil
from zipfile import ZipFile
import numpy as np

import observe105 as w
import rebound103 as r
from market import utc
from observe105 import m,o,ROOT,OUT,DAY,STEP,MINUTE,OPEN,CLOSE,START,ASSETS
from history24_source import public,write,FLOOR,MAX
from tape71 import tape


INITIAL=r.q.INITIAL
ARCHIVE=ROOT/"archive"


def source(day,asset,kind):
    m.check(day>=START and day%DAY==0 and asset in ASSETS and kind in ("klines","trades"),"Bad file request")
    current=utc(day)[:10]
    symbol=asset+"USDC"
    bars=kind=="klines"
    name=symbol+("-1m-" if bars else "-trades-")+current+".zip"
    url="https://data.binance.vision/data/spot/daily/"+kind+"/"+symbol+("/1m/" if bars else "/")+name
    ARCHIVE.mkdir(exist_ok=True,parents=True)
    path=ARCHIVE/name
    sig=path.with_suffix(".zip.CHECKSUM")
    known=sig.read_bytes() if sig.exists() else public(url+".CHECKSUM",1024)
    digest,member=known.decode("ascii").split()
    m.check(member.lstrip("*")==name and len(digest)==64,"Wrong archive name")
    cap=2_000_000 if bars else MAX
    if not path.exists():
        # A separate bounded archive avoids writing into any other observer's folders.
        local=m.BASE/"data/forward86/archive"/name
        if local.exists() and local.stat().st_size<=cap and m.digest(local)==digest:
            body=local.read_bytes()
        else:
            body=public(url,cap)
        used=sum(p.stat().st_size for p in ARCHIVE.iterdir() if p.is_file())
        m.check(used+len(body)+len(known)<=2_000_000_000 and shutil.disk_usage(ROOT).free>FLOOR+len(body),
                "Observer archive limit")
        m.check(sha256(body).hexdigest()==digest,"Bad archive checksum")
        write(path,body)
    m.check(path.stat().st_size<=cap and m.digest(path)==digest,"Stored input changed")
    with ZipFile(path) as z:
        m.check(z.namelist()==[path.stem+".csv"] and z.infolist()[0].file_size<=
                (10_000_000 if bars else 2_500_000_000),"Unexpected archive")
    if not sig.exists():
        write(sig,known)
    return dict(path=str(path),sha=digest,day=current,asset=asset)


def candles(day,asset,hashes):
    ref=source(day,asset,"klines")
    hashes[ref["path"]]=ref["sha"]
    with ZipFile(ref["path"]) as z:
        return w.feed.parse(z.read(z.namelist()[0]),day,day+DAY)


def reconcile(day,rows,raw,frozen):
    m.check(raw.shape==(1440,len(ASSETS),8),"Invalid daily prices")
    recorded={row[0]:row for row in rows}
    m.check(len(recorded)==len(rows),"Duplicate slot")
    gap=[]
    first=False
    selected=None
    discrepancies=[]
    for at in range(day+OPEN,day+CLOSE+1,STEP):
        if at not in recorded:
            gap.append(utc(at))
            continue
        _,received,saved,ver,digest,text,shock,chosen,missing=recorded.pop(at)
        m.check(at<=received<=saved<at+MINUTE and ver==frozen and missing==len(gap),
                "Incorrect clock, version or missing count")
        fields=json.loads(text)
        m.check(shock==w.candidate(fields) and chosen==(shock if not first and not gap else ""),
                "Unexpected recorded selection")
        minute=(at-day)//MINUTE
        expected,signature=w.features(raw[minute-20:minute])
        if digest!=signature or fields!=expected:
            discrepancies.append(dict(at=at,live=shock,archive=w.candidate(expected)))
        if chosen:
            selected=dict(asset=chosen,minute=minute,saved=saved)
        first=first or bool(shock)
    m.check(not recorded,"Outside decision window")
    event=w.signals.detect(raw)
    archived=(dict(asset=event["asset"],minute=event["immediate"]) if event else None)
    return dict(selected=selected,archive=archived,gaps=gap,changes=discrepancies,recorded=len(rows))


def account(day,scenario,proposal,market,prior):
    acc=r.q.Account("immediate",scenario,diagnostics=False)
    if prior:
        for field in ("cash","peak","drawdown","halt"):
            setattr(acc,field,prior[field])
    blank=np.zeros((o.N,len(ASSETS)))
    scores=blank.copy()
    if proposal:
        scores[proposal["minute"]//5,ASSETS.index(proposal["asset"])]=1.
    date=utc(day)[:10]
    acc.day(date,scores,blank,blank,lambda _:market,r.hour)
    tx=None
    if acc.ledger:
        _,minute,asset,cap,t=acc.ledger[0]
        tx=dict(asset=asset,minute=minute,budget=cap,first=t.first,trigger=t.trigger,sale=t.sale,
                last=t.last,paid=t.paid,qty=t.qty,left=t.left,gross=t.gross,fees=t.fees,
                slip=t.slip,net=t.net,reason="hour" if t.reason=="model" else t.reason)
    return dict(cash=acc.cash,peak=acc.peak,drawdown=acc.drawdown,halt=acc.halt,
                net=acc.daily[date],submitted=len(acc.orders),trade=tx)


def settlement(day,rows,previous,frozen):
    hashes={}
    raw=np.stack([candles(day,k,hashes) for k in ASSETS],axis=1)
    result=reconcile(day,rows,raw,frozen)
    proposal=result["selected"]
    market=None
    if proposal:
        asset=proposal["asset"]
        record=source(day,asset,"trades")
        hashes[record["path"]]=record["sha"]
        x=raw[:,ASSETS.index(asset)]
        market=o.f.Market(tape(record,x),x[:,3])
    accounts={sc:account(day,sc,proposal,market,previous.get("accounts",{}).get(sc)) for sc in o.SCENARIOS}
    basis=previous.get("basis",float(raw[0,ASSETS.index("BTC"),0]))
    mark=float(raw[-1,ASSETS.index("BTC"),3])
    _,_,buy,sell=o.f.rates("normal")
    growth=mark*sell/(basis*buy)
    return dict(**result,day=day,accounts=accounts,inputs=hashes,version=frozen,
                basis=basis,btc=INITIAL*growth,ticket=INITIAL+o.f.TICKET*(growth-1))


def history(db,frozen):
    out=[]
    for day,ver,payload in db.execute("select day,version,payload from settlements order by day"):
        row=json.loads(payload)
        m.check(day==START+len(out)*DAY==row["day"] and ver==frozen==row["version"],"Bad settlement chain")
        out.append(row)
    return out


def export(rows):
    days,trades=[],[]
    for row in rows:
        for sc,res in row["accounts"].items():
            date=utc(row["day"])[:10]
            days.append([date,sc,row["recorded"],len(row["gaps"]),len(row["changes"]),res["submitted"],
                int(bool(res["trade"])),res["net"],res["cash"],100*res["drawdown"],res["halt"],
                INITIAL,row["ticket"],row["btc"]])
            if res["trade"]:
                trades.append([date,sc,*res["trade"].values()])
    m.save_csv(OUT/"days.csv","date scenario recorded gaps differences orders fills net cash drawdown_pct halt flat btc_ticket btc_full",days)
    m.save_csv(OUT/"trades.csv","date scenario asset minute budget first trigger sale last paid qty left gross fees slip net reason",trades)


def settle(now,frozen):
    with closing(w.database()) as db:
        past=history(db,frozen)
        day=START+DAY*len(past)
        if now<day+DAY:
            export(past)
            return False
        rows=db.execute("select * from observations where at>=? and at<? order by at",(day,day+DAY)).fetchall()
        result=settlement(day,rows,past[-1] if past else {},frozen)
        with db:
            db.execute("insert into settlements values(?,?,?)",(day,frozen,json.dumps(result,allow_nan=False)))
        export(past+[result])
        return True
