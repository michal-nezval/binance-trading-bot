"""Audit old primary returns and extract BTC-led days from prior USDC closes."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import numpy as np
import btc_strength
import history119 as h
import archives122 as src
from history119 import m,a

ROOT=m.BASE/"reports/leaders163"
DAYS=h.DAYS[31:]
WINDOWS=dict(old=tuple(d for d in DAYS if d<a.DAYS[0]),recent=a.DAYS,combined=DAYS)
LOAD=lambda p:json.loads(p.read_text())


def version():
    return dict(h.version(),**{k:m.digest(m.BASE/k) for k in ("leaders163.py","plan163.json","btc_strength.py",
        "reports/strength/orders.csv","reports/daily/weekly/trades.csv","reports/daily/weekly/summary.csv",
        "reports/transfer28/USDC-orders.csv","reports/regime157/decisions.csv","source110.py","archives122.py")})


def read(name):
    with (m.BASE/"reports"/name).open(newline="",encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def heritage():
    orders={(r["planned_utc"][:10],r["pair"]):int(r["trend"]) for r in read("strength/orders.csv")
            if r["basket"]=="main" and r["rule"]=="both"}
    paths=defaultdict(list)
    for r in read("daily/weekly/trades.csv"):
        if r["market"]!="normal" or r["rule"]!="selective":
            continue
        d=r["day"]
        m.check(d==r["entry_utc"][:10]==r["last_sale_utc"][:10] and float(r["residual"])==0,"Overnight inventory")
        trend=orders.pop((d,r["pair"]))
        paths[d[:4],trend].append((d,float(r["pnl"])))
    base,=[v for v in read("daily/weekly/summary.csv") if (v["market"],v["period"],v["rule"])==("normal","full","selective")]
    total=sum(x for rows in paths.values() for _,x in rows)
    m.check(not orders and abs(total-10000*float(base["net"]))<1e-6,"USDT ledger mismatch")
    return [dict(year=y,trend=k,trades=len(rows),days=len(set(d for d,_ in rows)),net=sum(x for _,x in rows))
            for (y,k),rows in sorted(paths.items())]


def select(prior):
    m.check(prior.shape==(31,8) and np.isfinite(prior).all() and (prior>0).all(),"Missing daily close")
    if not btc_strength.strength(prior[:,0]).allow("both"):
        return []
    week=prior[-1]/prior[-8]-1
    return [m.ASSETS[j] for j in sorted(range(8),key=lambda j:(-week[j],m.ASSETS[j])) if week[j]>0][:2]


def jobs(signals):
    return [(d,k) for d,names in signals.items() if d in WINDOWS["old"] for k in sorted(set(names+["BTC"]))]


def run():
    code=version()
    m.check(m.ASSETS[0]=="BTC" and tuple(WINDOWS["old"])+tuple(a.DAYS)==tuple(DAYS),"Bad universe")
    old=heritage()
    sha=LOAD(h.archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    panel=[]
    for month in sorted(set(d[:7] for d in h.DAYS)):
        days=[d for d in h.DAYS if d.startswith(month)]
        panel.extend(h.load_month(month,days,sha,verified)[:,-1,:,3].copy())
    panel=np.stack(panel)
    signals={}
    for i,d in enumerate(DAYS):
        chosen=select(panel[i:i+31])
        if chosen:
            signals[d]=chosen
    control=defaultdict(list)
    for r in read("transfer28/USDC-orders.csv"):
        if r["rule"]=="both" and int(r["trend"]):
            control[r["planned_utc"][:10]].append(r["pair"][:-4])
    m.check(all(signals[d]==v for d,v in control.items()),"Different earlier ranks")
    overlap=[r["day"] for r in read("regime157/decisions.csv")
             if r["model"]=="regime" and int(r["take"]) and r["day"] in signals]
    tasks=jobs(signals)
    m.check(code==version(),"Version drift")
    ROOT.mkdir(exist_ok=True,parents=True)
    data=dict(code=code,old=old,signals=signals,confirmed=len(control),overlap=overlap)
    m.atomic(ROOT/"signals.json",json.dumps(data,indent=2))
    print(old)
    print(len(DAYS),len(signals),len(control),overlap,len(tasks),sum(not src.path(*j).exists() for j in tasks))


def fetch():
    data=LOAD(ROOT/"signals.json")
    m.check(data["code"]==version(),"Signal inputs changed")
    tasks=jobs(data["signals"])
    with ThreadPoolExecutor(4) as pool:
        rows=list(pool.map(src.fetch,tasks))
    info=dict(source=m.digest(ROOT/"signals.json"),records=rows)
    m.atomic(ROOT/"archives.json",json.dumps(info,indent=2))
    print(len(rows),sum(r[3] for r in rows))


if __name__=="__main__":
    import sys
    m.lower_priority()
    fetch() if sys.argv[1:]==["--archives"] else run()
