"""Reprice 24h breakout events with one concurrent position and tick-level executions."""
import csv
import json
import math
import time
import numpy as np

import breakout100 as b
import tape100 as tape
import account95 as q
import performance95 as perf
from breakout100 import a,m,o,ROOT,DAYS,ARMS


KEYS=tuple((arm,scenario) for arm in ARMS for scenario in o.SCENARIOS)


def version():
    return {f:m.digest(m.BASE/f) for f in ("simulate100.py","account95.py","positions95.py",
            "performance95.py","tape100.py","reports/breakout100/signals.json",
            "reports/breakout100/matched.json","reports/tape100/manifest.json")}


def hold(slot,state):
    elapsed=round(math.expm1(float(state[0,0])))
    m.check(0<elapsed<=b.SPEC["hold"] and elapsed%b.STEP==0,"Unexpected holding time")
    return (1. if elapsed==b.SPEC["hold"] else -1.,.5,.5)


def matched():
    info=a.ready94.load(ROOT/"matched.json")
    m.check(info["scores"]==m.digest(ROOT/"scores.npz") and info["digest"]==m.digest(ROOT/"matched.csv"),
            "Different reference results")
    with (ROOT/"matched.csv").open(newline="") as src:
        rows={(r["day"],int(r["minute"]),r["asset"]):r for r in csv.DictReader(src)}
    m.check(len(rows)==info["arms"]["plain"]["slots"],"Incomplete reference set")
    return rows,info["arms"]


def verify_reference(score,day,market,refs):
    """Verify every selected outcome at the original 125 USDC reference size."""
    for i in np.flatnonzero(score.max(1)>0):
        k=int(score[i].argmax())
        key=day,int(i)*b.STEP,m.ASSETS[k]
        ref=refs.pop(key)
        m.check(float(ref["multiple"])==score[i,k],"Wrong turnover")
        t=q.order(market(k),int(i),o.f.TICKET,"normal",hold,diagnostics=False)
        finish=o.MISSING if t is None else o.RESIDUAL if t.left else t.last
        net=0. if t is None else t.net
        m.check(int(ref["finish"])==finish and abs(float(ref["selected"])-net)<1e-8,"Outcome disagreement")


def simulate(accounts,scores,files,progress,refs=None):
    blank=np.zeros((o.N,b.W))
    for j,day in enumerate(DAYS):
        if j%30==0:
            progress(day)
        markets={}
        def market(k):
            if k not in markets:
                markets[k]=tape.read(day,m.ASSETS[k],files)
            return markets[k]
        for (arm,_,_),acc in accounts.items():
            acc.day(day,scores[arm][j],blank,blank,market,lambda k,t,state:hold(t,state))
        if refs is not None:
            verify_reference(scores["plain"][j],day,market,refs)
    m.check(not refs,"Orphan reference")


def describe(acc):
    m.check(tuple(acc.daily)==DAYS,"Incomplete days")
    stats=acc.summary()
    stats.update(early=sum(v for day,v in acc.daily.items() if day<tape.t.TEST[0]),
                 recent=sum(v for day,v in acc.daily.items() if day>=tape.t.TEST[0]),
                 stops=sum(int(t.reason=="risk") for *_,t in acc.ledger),
                 paid=sum(t.paid for *_,t in acc.ledger))
    return stats


def evaluate(accounts,comparison):
    result={}
    reference=comparison["volume"]
    passed=bool(reference["slots"] and reference["net"]>0 and reference["lift"]>0)
    for scenario in o.SCENARIOS:
        bounds=perf.bootstrap(*(list(accounts[k,scenario,"standard"].daily.values()) for k in ARMS))
        bounds["vs_plain"]=bounds.pop("vs_price")
        arms={}
        for k in ARMS:
            arms[k]={v:describe(accounts[k,scenario,v]) for v in ("standard","ex3","diagnostic")}
            arms[k]["removed"]=accounts[k,scenario,"ex3"].excluded
        volume=arms["volume"]
        row=volume["standard"]
        ok=row["active_days"]>=30 and min(row["early"],row["recent"])>0 and all(
            not volume[v]["halt"] and volume[v]["net"]>0 for v in ("standard","ex3"))
        if scenario=="normal":
            ok=ok and all(r["low"]>0 for r in bounds.values())
        passed=passed and ok
        result[scenario]=dict(arms=arms,bounds=bounds,passed=ok)
    return dict(scenarios=result,passed=passed,reference=comparison)


def ledgers(accounts):
    days,orders,trades=[],[],[]
    for key,acc in accounts.items():
        days.extend((*key,day,value) for day,value in acc.daily.items())
        for day,minute,asset,ratio,_,_,cap,filled,net in acc.orders:
            orders.append((*key,day,minute,asset,ratio,cap,filled,net))
        for day,minute,asset,cap,t in acc.ledger:
            m.check(t.trigger<=minute+b.SPEC["hold"] and (t.reason=="risk" or t.trigger==minute+b.SPEC["hold"]),
                    "Wrong holding time")
            trades.append((*key,day,minute,asset,cap,t.first,t.trigger,t.sale,t.last,
                           "time" if t.reason=="model" else t.reason,t.qty,t.paid,t.left,
                           t.gross,t.fees,t.slip,t.net))
    output={}
    for stem,header,data in (("days","net",days),("orders","minute asset ratio budget filled net",orders),
             ("trades","minute asset budget first trigger sale last reason qty paid left gross fees slip net",trades)):
        file=ROOT/(stem+".csv")
        m.save_csv(file,"arm scenario variant day "+header,data)
        output[stem]=m.digest(file)
    return output


def run():
    files=tape.manifest()
    code=version()
    scores=b.load()
    refs,summary=matched()
    started=time.time()
    def publish(stage,day="",issue=""):
        m.atomic(ROOT/"status.json",json.dumps(dict(stage=stage,day=day,issue=issue,
                 start=started,updated=time.time()),indent=2))
    publish("loading")
    try:
        accounts={}
        for k,scenario in KEYS:
            for name in ("standard","diagnostic"):
                accounts[k,scenario,name]=q.Account(k,scenario,protected=name=="standard",diagnostics=False)
        simulate(accounts,scores,files,lambda day:publish("standard",day),refs)
        reduced={}
        for k,scenario in KEYS:
            daily=accounts[k,scenario,"standard"].daily
            omit=tuple(sorted(daily,key=daily.get,reverse=True)[:3])
            reduced[k,scenario,"ex3"]=q.Account(k,scenario,excluded=omit,diagnostics=False)
        simulate(reduced,scores,files,lambda day:publish("ex3",day))
        accounts.update(reduced)
        result=evaluate(accounts,summary)
        result.update(files=ledgers(accounts),code=code,dates=[DAYS[0],DAYS[-1]],days=len(DAYS))
        m.check(version()==code and files==tape.manifest(),"Inputs changed during replay")
        m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
        publish("done")
        for arm,scenario in KEYS:
            stats=result["scenarios"][scenario]["arms"][arm]["standard"]
            print(arm,scenario,stats["filled"],round(stats["net"],2),stats["halt"])
    except Exception as exc:
        publish("failed",issue=str(exc)[:420])
        raise


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"simulate100.lock") as locked:
        if locked:
            run()
