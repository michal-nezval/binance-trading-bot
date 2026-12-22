"""Reconcile older public USDC trades and compare first-event and confirmation accounts."""
import csv
import json
from zipfile import ZipFile
import numpy as np

import source104 as src
import rebound103 as r
from rebound103 import a,m,o,tape,s


ROOT=src.OUT


def inventory():
    meta=a.ready94.load(ROOT/"source.json")
    file=ROOT/"archives.csv"
    m.check(meta["plan"]==m.digest(m.BASE/"plan104.json") and meta["code"]==m.digest(m.BASE/"source104.py")
            and meta["signals"]==m.digest(s.ROOT/"signals.json") and meta["digest"]==m.digest(file),"Stale input")
    with file.open(newline="") as stream:
        rows=list(csv.DictReader(stream))
    m.check([(row["day"],row["asset"]) for row in rows]==src.jobs(),"Missing days")
    return {row["day"]:row for row in rows}


def original(row,signal):
    day,asset=row["day"],row["asset"]
    path=src.path(day,asset)
    m.check(signal["asset"]==asset and m.digest(path)==row["digest"] and
            str(path.relative_to(m.BASE))==row["path"],"Changed source")
    raw=r.raw_event("USDC",day,signal)
    n=int(raw[:,6].sum())
    grid=np.zeros((1440,len(m.COLUMNS)))
    start=m.stamp(day)*1000
    data=np.empty((n,5))
    pos=0
    last=None
    with ZipFile(path) as z,z.open(path.stem+".csv") as stream:
        while True:
            batch=stream.readlines(6_000_000)
            if not batch:
                break
            x=np.loadtxt(batch,delimiter=",",usecols=range(6),converters={5:m.side},encoding="bytes",ndmin=2)
            if day<"2025-01-01":
                x[:,4]*=1000
            last=m.accumulate(grid,x,start,last)
            data[pos:pos+len(x)]=x[:,1:]
            pos+=len(x)
    m.check(n==pos and n>0,"Trade count mismatch")
    m.finalize(grid,raw,raw[0,3])
    data[:,3]-=start
    return o.f.Market(data,raw[:,3])


def ready(arm,groups):
    for label,group in groups.items():
        for scenario,row in group.items():
            tests=row["arms"][arm]
            if any(t["halt"] or t["net"]<=0 for t in tests.values()):
                return False
            if label=="combined" and tests["standard"]["active_days"]<30:
                return False
            if scenario=="normal" and label=="combined" and row["bounds"]["vs_cash_"+arm]["low"]<=0:
                return False
    return True


def version():
    return {f:m.digest(m.BASE/f) for f in ("replay104.py","source104.py","plan104.json",
             "reports/shocks104/source.json","reports/shocks103/result.json",*r.version())}


def run():
    code=version()
    old=a.ready94.load(s.ROOT/"result.json")
    m.check(old["inputs"]==r.version(),"Old comparison changed")
    data=s.load()
    rows=inventory()
    files=tape.manifest()
    markets={}
    for day,row in rows.items():
        markets[day]=original(row,data["old_usdc"][day]["signal"])
    trade_count=sum(len(x.buy.times)+len(x.sell.times) for x in markets.values())
    def loader(day,signal):
        if day not in markets:
            markets[day]=tape.read(day,signal["asset"],files)
        return markets[day]
    blocks=dict(old_usdc=data["old_usdc"],prints=data["prints"],combined={**data["old_usdc"],**data["prints"]})
    m.check(tuple(blocks["combined"])==s.dates("2024-04-01",s.END),"Missing dates")
    groups={}
    accounts={}
    for label,events in blocks.items():
        acc=r.replay(events,loader)
        accounts[label]=acc
        group=r.describe(acc)
        if label=="prints":
            m.check(json.loads(json.dumps(group))==old["groups"][label],"Changed reference")
        for scenario,stats in group.items():
            bounds=stats["bounds"]
            bounds["vs_cash_confirmed"]=bounds.pop("vs_cash")
            daily=list(acc["immediate",scenario,"standard"].daily.values())
            bounds["vs_cash_immediate"]=r.perf.bootstrap(daily,np.zeros(len(daily)))["vs_cash"]
        groups[label]=group
    hashes=r.save_ledgers(accounts,ROOT)
    m.check(version()==code and files==tape.manifest(),"Inputs changed")
    result=dict(groups=groups,files=hashes,inputs=code,older_trades=trade_count,
                passed={arm:ready(arm,groups) for arm in r.ARMS})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(trade_count,result["passed"])
    for label,group in groups.items():
        for sc,stats in group.items():
            for arm,values in stats["arms"].items():
                print(label,sc,arm,values["standard"]["filled"],
                      *(round(row["net"],3) for row in values.values()))


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"replay104.lock") as locked:
        if locked:
            run()
