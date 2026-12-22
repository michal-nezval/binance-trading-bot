"""Rebuild exact cumulative trade volumes for repeated account simulations."""
import json
import os
import shutil
import time
from types import SimpleNamespace

import numpy as np

from model95 import m,o,DAYS,folds
from tape71 import tape

f=o.f
ROOT=m.BASE/"data/tape95"
OUT=m.BASE/"reports/tape95"
TEST=DAYS[folds("buy")[0].test.start:]
CODE=("tape95.py","fills93.py","plan95.json","plan40.json","tape71.py","prints65.py",
      "model95.py","outcomes93.py",*m.FILES)


def version():
    return {f:m.digest(m.BASE/f) for f in CODE}


def path(day,asset):
    m.check(day in TEST and asset in m.ASSETS,"Out of evaluation range")
    return ROOT/f"{day}-{asset}.npz"


class Cumulative(f.Ladder):
    def __init__(self,z,prefix):
        self.times=z[prefix+"times"]
        self.amount=z[prefix+"amount"]
        self.other=z[prefix+"other"]
        self.boundaries=np.searchsorted(self.times,np.arange(1441,dtype=np.int64)*f.MINUTE)
        m.check(self.boundaries[0]==0 and self.boundaries[-1]==len(self.times) and
                len(self.amount)==len(self.other)==len(self.times)+1 and
                self.amount[0]==self.other[0]==0,"Invalid cumulative tape")


def save(dst,market,raw,reference,day,asset):
    values={}
    for side in ("buy","sell"):
        for field in ("times","amount","other"):
            values[side+field]=getattr(getattr(market,side),field)
    tmp=dst.with_suffix(".part")
    with tmp.open("wb") as stream:
        np.savez(stream,close=market.close,day=day,asset=asset,raw=raw,reference=reference,**values)
    tmp.replace(dst)


def read(dst,day,asset,record):
    raw,reference,n,sha=record
    m.check(m.digest(dst)==sha,"Changed account tape")
    with np.load(dst,allow_pickle=False) as z:
        m.check((z["day"].item(),z["asset"].item(),z["raw"].item(),z["reference"].item())==
                (day,asset,raw,reference),"Wrong account tape")
        result=SimpleNamespace(close=z["close"],buy=Cumulative(z,"buy"),sell=Cumulative(z,"sell"))
    m.check(result.close.shape==(1440,) and len(result.buy.times)+len(result.sell.times)==n,
            "Incomplete account tape")
    return result


def build(day,asset,record):
    raw,reference,n=record
    dst=path(day,asset)
    ref,expected=m.candles(day,asset)
    m.check(reference==expected and ref[:,6].sum()==n,"Mismatched candles")
    source=m.target(day,0,asset,"raw",quote="USDC")
    market=f.Market(tape(dict(path=source,asset=asset,day=day,sha=raw),ref),ref[:,3])
    save(dst,market,raw,reference,day,asset)
    return (*record,m.digest(dst))


def run():
    records=o.inventory()
    initial=version()
    needed=sum(records[d,a][2]*24+20000 for d in TEST for a in m.ASSETS)
    m.check(needed<8_000_000_000 and shutil.disk_usage(ROOT).free>m.FLOOR+needed,"Tape space limit")
    status=dict(start=time.time(),pid=os.getpid(),completed=0,total=len(TEST)*len(m.ASSETS),bytes=0)
    files={}
    def publish(state):
        status.update(state=state,updated=time.time(),completed=len(files))
        m.atomic(OUT/"status.json",json.dumps(status,indent=2))
    publish("running")
    try:
        for d in TEST:
            m.check(version()==initial,"Tape code changed")
            if (ROOT/"pause").exists() or shutil.disk_usage(ROOT).free<m.FLOOR+1_000_000_000:
                publish("paused")
                return
            for asset in m.ASSETS:
                dst=path(d,asset)
                files[dst.name]=build(d,asset,records[d,asset])
                status["bytes"]+=dst.stat().st_size
            publish("running")
        m.check(o.inventory()==records and initial==version(),"Tape source changed")
        m.atomic(OUT/"manifest.json",json.dumps(dict(files=files,sources=initial,
                 verified=m.digest(m.OUT/"verified.json")),indent=2))
        publish("done")
    except Exception as exc:
        status["issue"]=str(exc)[:320]
        publish("failed")
        raise


def manifest():
    info=json.loads((OUT/"manifest.json").read_text())
    m.check(json.loads((OUT/"status.json").read_text())["state"]=="done" and
            info["sources"]==version() and info["verified"]==m.digest(m.OUT/"verified.json") and
            set(info["files"])=={path(d,a).name for d in TEST for a in m.ASSETS},"Incomplete account tapes")
    return info["files"]


if __name__=="__main__":
    m.lower_priority()
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    with m.single_instance(ROOT/"build.lock") as locked:
        if locked:
            run()
