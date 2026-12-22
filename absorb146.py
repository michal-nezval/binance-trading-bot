"""Only closed price/flow bars and contemporaneous book snapshots are used for entry."""
import csv
import json
import numpy as np
import data95 as data
import execution135 as e
import score132 as ref
from data95 import a,m

ROOT=m.BASE/"reports/absorb146"
DAYS=a.DAYS
CUT=DAYS.index("2026-04-01")
WINDOWS=dict(early=DAYS[:CUT],recent=DAYS[CUT:],combined=DAYS)
ARMS=("base","known","confirmed","rejected","btc","ten","shock","either")


def version():
    return dict(ready=a.verified(),**{k:m.digest(m.BASE/k) for k in ("plan146.json","absorb146.py","data95.py",
            "model95.py","signals93.py","book94.py","score132.py","reports/breadth132/signals.json",
            "reports/size135/result.json","reports/size135/audit.json","reports/tape100/manifest.json",
            "reports/tape95/manifest.json","execution135.py","fills141.py","size111.py","capacity111.py",
            "performance95.py")})


def choose(price):
    n=min(len(price),268)
    if n<5:
        return None
    col=lambda name:price[:n,:,a.PRICE.index(name)].astype(float)
    earlier=col("move_15m")[3:-1]
    recent=col("move_5m")[4:]
    quote=np.expm1(col("quote_5m")[4:])
    pressure=col("pressure_5m")[4:]
    active=col("active_fraction_5m")[4:]
    ok=(earlier<=np.log(.99))&(recent>=0)&(quote>=50000)&(pressure<=-1/3)&(active==1.)
    choices=np.flatnonzero(ok.any(1))
    if not len(choices):
        return None
    j=int(choices[0])
    k=int(np.argmax(np.where(ok[j],-pressure[j]*quote[j],-np.inf)))
    return j+4,k


def classify(book):
    mid=float(book[a.BOOK.index("mid_move_bp_5m")])
    change=float(book[a.BOOK.index("bid_growth_5m")])
    if not np.isfinite([mid,change]).all():
        return "missing"
    return "confirmed" if mid>=0 and change>=0 else "rejected"


def calendar(records):
    old=ref.schedule()
    out={}
    for day in DAYS:
        g=out[day]={}
        if day in records:
            r=records[day]
            choice=int(r["minute"]),m.ASSETS.index(r["asset"])
            g["base"]=choice
            if r["state"]!="missing":
                g["known"]=choice
                g[r["state"]]=choice
                if "confirmed" in g:
                    g["ten"]=choice
                    g["btc"]=choice[0],0
        shock=old.get(day,{}).get("broad3")
        if shock:
            g["shock"]=shock
        if "confirmed" in g or shock:
            g["either"]=shock if shock and ("confirmed" not in g or shock[0]<=g["confirmed"][0]) else g["confirmed"]
    return out


def read():
    info=a.ready94.load(ROOT/"signals.json")
    path=ROOT/"signals.csv"
    m.check(info["code"]==version() and m.digest(path)==info["sha"],"Changed inputs")
    with path.open(newline="") as src:
        records={r["day"]:r for r in csv.DictReader(src)}
    m.check(len(records)==info["counts"]["base"],"Missing proposal")
    return calendar(records)


def run():
    code=version()
    prices,books=data.load_inputs()
    prices=prices.reshape(len(DAYS),288,8,-1)
    books=books.reshape(len(DAYS),288,8,-1)
    rows=[]
    for d,day in enumerate(DAYS):
        found=choose(prices[d])
        if not found:
            continue
        slot,k=found
        m.check(choose(prices[d,:slot]) is None and choose(prices[d,:slot+1])==found,"Future data")
        state=classify(books[d,slot,k])
        x=lambda field,offset=0:float(prices[d,slot-offset,k,a.PRICE.index(field)])
        b=lambda field:float(books[d,slot,k,a.BOOK.index(field)])
        rows.append((day,slot*5,m.ASSETS[k],state,np.expm1(x("move_15m",1)),np.expm1(x("move_5m")),
              np.expm1(x("quote_5m")),x("pressure_5m"),b("mid_move_bp_5m"),b("bid_growth_5m")))
    ROOT.mkdir(exist_ok=True,parents=True)
    file=ROOT/"signals.csv"
    m.save_csv(file,"day minute asset state prior change turnover pressure mid_bp log_bid_growth",rows)
    with file.open(newline="") as src:
        events=calendar({r["day"]:r for r in csv.DictReader(src)})
    counts={arm:sum(arm in g for g in events.values()) for arm in ARMS}
    m.check(counts["shock"]==20 and version()==code,"Calendar mismatch")
    m.atomic(ROOT/"signals.json",json.dumps(dict(code=code,sha=m.digest(file),counts=counts),indent=2))
    print(counts,"separate",sum("confirmed" in g and "shock" not in g for g in events.values()))


if __name__=="__main__":
    m.lower_priority()
    run()
