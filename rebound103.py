"""Replay a first confirmed recovery or an immediate purchase on separate accounts."""
import json
import math
from types import SimpleNamespace
import numpy as np

import shocks103 as s
import account95 as q
import performance95 as perf
import tape100 as tape
from shocks103 import BLOCKS,ROOT,m,a,o


ARMS=("confirmed","immediate")
OUTLIER="2025-10-10"
KEYS=tuple((arm,sc) for arm in ARMS for sc in o.SCENARIOS)


class MinuteSide:
    """Approximation used only on the separately reported older minute series."""
    def __init__(self,price,turnover,buy):
        self.rate=1/price if buy else price
        self.amount=turnover if buy else turnover/price

    def take(self,start,until,cap,share):
        m.check(np.ndim(start)==0 and np.ndim(cap)==0 and cap>0 and
                0<=start<np.min(until)<=np.max(until)<=1440,"Invalid minute request")
        n=int(np.max(until))
        consumed=np.minimum(cap,np.cumsum(self.amount[start:n]*share))
        pieces=np.diff(consumed,prepend=0.)
        got=np.cumsum(pieces*self.rate[start:n])
        slots=np.arange(start,n,dtype=np.int64)*o.f.MINUTE
        first=np.minimum.accumulate(np.where(pieces>0,slots,1440*o.f.MINUTE))
        last=np.maximum.accumulate(np.where(pieces>0,slots,-1))
        elapsed=np.asarray(until)-start-1
        return o.f.Fill(consumed[elapsed],got[elapsed],np.where(last[elapsed]<0,-1,first[elapsed]),last[elapsed])


def minutes(raw):
    base,quote,buy=raw[:,4],raw[:,5],raw[:,7]
    px=np.divide(quote,base,out=raw[:,3].copy(),where=base>0)
    m.check(len(px)==1440 and np.isfinite(raw).all() and (px>0).all() and
            ((buy>=0)&(buy<=quote)).all(),"Invalid proxy")
    return SimpleNamespace(buy=MinuteSide(px,buy,True),sell=MinuteSide(px,quote-buy,False),close=raw[:,3])


def raw_event(quote,day,signal):
    path=s.CACHE/f"{quote}-{day}.npz"
    m.check(m.digest(path)==signal["data"],"Changed event candles")
    with np.load(path,allow_pickle=False) as z:
        m.check((z["day"].item(),z["quote"].item(),z["asset"].item())==
                (day,quote,signal["asset"]),"Wrong event")
        return z["data"]


def hour(k,t,state):
    elapsed=round(math.expm1(float(state[0,0])))
    m.check(0<elapsed<=60,"Late exit")
    return (1. if elapsed==60 else -1.,.5,.5)


def replay(events,loader):
    markets={day:loader(day,item["signal"]) for day,item in events.items() if item["signal"]}
    empty=np.zeros((o.N,len(m.ASSETS)))
    def run(arm,scenario,excluded=()):
        acc=q.Account(arm,scenario,excluded=excluded,diagnostics=False)
        for day,item in events.items():
            signal=item["signal"]
            x=empty
            if signal and signal[arm] is not None:
                minute=signal[arm]
                m.check(not item["excluded"] and 20<=minute<=1350 and minute%5==0,"Bad entry time")
                x=empty.copy()
                x[minute//5,m.ASSETS.index(signal["asset"])]=1.
            acc.day(day,x,empty,empty,lambda k:markets[day],hour)
        return acc
    accounts={}
    for arm,scenario in KEYS:
        full=run(arm,scenario)
        omit=tuple(sorted(full.daily,key=full.daily.get,reverse=True)[:3])
        accounts[arm,scenario,"standard"]=full
        accounts[arm,scenario,"ex3"]=run(arm,scenario,omit)
        if OUTLIER in events:
            accounts[arm,scenario,"without_oct10"]=run(arm,scenario,(OUTLIER,))
    return accounts


def describe(accounts):
    out={}
    for scenario in o.SCENARIOS:
        stats={}
        for arm in ARMS:
            stats[arm]={variant:dict(**acc.summary(),omitted=acc.excluded,
                         stops=sum(t.reason=="risk" for *_,t in acc.ledger),
                         oct10=acc.daily.get(OUTLIER)) for (k,sc,variant),acc in accounts.items()
                         if k==arm and sc==scenario}
        bounds=perf.bootstrap(*(list(accounts[k,scenario,"standard"].daily.values()) for k in ARMS))
        bounds["vs_immediate"]=bounds.pop("vs_price")
        out[scenario]=dict(arms=stats,bounds=bounds)
    return out


def passed(groups):
    for key,group in groups.items():
        for scenario,row in group.items():
            chosen=row["arms"]["confirmed"]
            if not all(acc["net"]>0 and not acc["halt"] for acc in chosen.values()):
                return False
            if key=="prints":
                if chosen["standard"]["active_days"]<30:
                    return False
                if scenario=="normal" and not all(v["low"]>0 for v in row["bounds"].values()):
                    return False
    return True


def save_ledgers(all_accounts,dest):
    trades,days,orders=[],[],[]
    for block,accounts in all_accounts.items():
        for key,acc in accounts.items():
            days.extend((block,*key,d,v) for d,v in acc.daily.items())
            for d,minute,asset,_,_,_,budget,filled,net in acc.orders:
                orders.append((block,*key,d,minute,asset,budget,filled,net))
            for d,minute,asset,budget,t in acc.ledger:
                m.check(t.trigger<=minute+60 and (t.reason=="risk" or t.trigger==minute+60),"Bad holding time")
                trades.append((block,*key,d,minute,asset,budget,t.trigger,t.last,t.paid,t.qty,
                               t.gross,t.fees,t.slip,t.net,t.left))
    out={}
    for name,extra,rows in (("orders","minute asset budget filled net",orders),("days","net",days),
            ("trades","minute asset budget trigger last paid qty gross fees slip net left",trades)):
        file=dest/(name+".csv")
        m.save_csv(file,"block arm scenario variant day "+extra,rows)
        out[name]=m.digest(file)
    return out


def version():
    return {f:m.digest(m.BASE/f) for f in ("rebound103.py","account95.py","positions95.py","performance95.py",
            "reports/shocks103/signals.json","tape100.py","reports/tape100/manifest.json")}


def run():
    initial=version()
    data=s.load()
    records=tape.manifest()
    accounts={}
    for block,events in data.items():
        def loader(day,signal):
            raw=raw_event(BLOCKS[block][0],day,signal)
            if block=="prints":
                result=tape.read(day,signal["asset"],records)
                np.testing.assert_array_equal(result.close,raw[:,3])
                return result
            return minutes(raw)
        accounts[block]=replay(events,loader)
    groups={block:describe(v) for block,v in accounts.items()}
    ledgers=save_ledgers(accounts,ROOT)
    m.check(version()==initial and tape.manifest()==records,"Changed panel")
    result=dict(groups=groups,passed=passed(groups),inputs=initial,files=ledgers)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    for name,group in groups.items():
        for arm in ARMS:
            stats=group["normal"]["arms"][arm]
            main=stats["standard"]
            print(name,arm,main["filled"],round(main["net"],3),round(stats["ex3"]["net"],3),main["halt"])


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"rebound103.lock") as locked:
        if locked:
            run()
