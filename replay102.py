"""Reprice the staggered directional candidate with entry-relative quarter-hour exits."""
import json
import math
import numpy as np

import clocks102 as c
import account95 as q
import performance95 as perf
import tape100 as tape
from clocks102 import a,m,o,ARMS,DAYS,ROOT

KEYS=tuple((arm,scenario) for arm in ARMS for scenario in o.SCENARIOS)


def exit_at(close,t,age):
    minute=t*5
    m.check(0<age<=minute and age%5==0 and minute<=o.f.END,"Unexpected position clock")
    if age<45 or age%15:
        return False
    return bool(close[minute-1]<close[minute-16]<close[minute-31])


def version():
    return {f:m.digest(m.BASE/f) for f in ("replay102.py","account95.py","positions95.py",
            "performance95.py","tape100.py","reports/clocks102/verified.json","reports/tape100/manifest.json")}


def simulate(accounts,scores,files):
    blank=np.zeros((o.N,len(m.ASSETS)))
    for j,day in enumerate(DAYS):
        cache={}
        def market(k):
            if k not in cache:
                cache[k]=tape.read(day,m.ASSETS[k],files)
            return cache[k]
        def sale(k,t,state):
            age=round(math.expm1(float(state[0,0])))
            close=market(k).close
            return (1. if exit_at(close,t,age) else -1.,.5,.5)
        # Account probability fields are unused. The action is based on the frozen bp score.
        for (arm,_,_),acc in accounts.items():
            acc.day(day,scores[arm][j],blank,blank,market,sale)


def original(accounts):
    root=m.BASE/"reports/filter85"
    trades=c.rows(root/"trades.csv")
    stats=c.rows(root/"simulation.csv")
    verified=0
    for scenario in o.SCENARIOS:
        account=accounts["quarter",scenario,"standard"]
        rows=[r for r in trades if r["arm"]=="all" and r["scenario"]==scenario]
        legacy=[row for row in account.ledger if row[0]<"2026-12-01"]
        for row,(day,minute,asset,budget,tx) in zip(rows,legacy,strict=True):
            m.check((row["decision"],row["asset"])==(f"{day} {minute//60:02d}:{minute%60:02d}",asset)
                    and int(row["sale_minute"])==tx.sale,"Different original trade")
            for name,val in dict(budget=budget,net=tx.net,cost=tx.paid,qty=tx.qty).items():
                m.check(math.isclose(float(row[name]),val,abs_tol=1e-8,rel_tol=1e-10),
                        "Different original settlement")
            verified+=1
        ref,=[r for r in stats if r["arm"]=="all" and r["scenario"]==scenario]
        total=sum(v for k,v in account.daily.items() if k<"2026-12-01")
        m.check(abs(float(ref["net"])-total)<1e-7,"Different historical account")
    return verified


def summary(acc):
    m.check(tuple(acc.daily)==DAYS,"Incomplete account dates")
    stats=acc.summary()
    def period(first,end):
        values=[v for d,v in acc.daily.items() if first<=d<end]
        return dict(net=sum(values),days=len(values),trades=sum(1 for d,*_ in acc.ledger if first<=d<end))
    stats["early"]=period(DAYS[0],"2026-04-01")
    stats["recent"]=period("2026-04-01","2026-12-20")
    stats["extension"]=period("2026-12-01","2026-12-20")
    stats["pre_december"]=period(DAYS[0],"2026-12-01")
    return stats


def evaluate(accounts,scores):
    result={}
    passed=True
    for scenario in o.SCENARIOS:
        bounds=perf.bootstrap(*(list(accounts[k,scenario,"standard"].daily.values()) for k in ARMS[:2]))
        bounds["vs_quarter"]=bounds.pop("vs_price")
        arms={}
        for arm in ARMS:
            reg=accounts[arm,scenario,"standard"]
            removed=accounts[arm,scenario,"ex3"]
            m.check(tuple(sorted(reg.daily,key=reg.daily.get,reverse=True)[:3])==removed.excluded,
                    "Wrong ex-three comparison")
            arms[arm]=dict(standard=summary(reg),ex3=summary(removed),removed=removed.excluded,
                           proposals=int((scores[arm].max(2)>0).sum()))
        std=arms["five"]["standard"]
        alt=arms["five"]["ex3"]
        ok=not std["halt"] and not alt["halt"] and std["active_days"]>=30 and min(
            std["net"],alt["net"],std["early"]["net"],std["recent"]["net"])>0
        if scenario=="normal":
            ok=ok and all(r["low"]>0 for r in bounds.values())
        result[scenario]=dict(arms=arms,bounds=bounds,passed=ok)
        passed=passed and ok
    return dict(scenarios=result,passed=passed)


def ledgers(accounts):
    days,orders,trades=[],[],[]
    for key,acc in accounts.items():
        days.extend((*key,day,value) for day,value in acc.daily.items())
        for day,minute,asset,bp,_,_,cap,filled,net in acc.orders:
            orders.append((*key,day,minute,asset,bp,cap,filled,net))
        for day,minute,asset,cap,t in acc.ledger:
            trades.append((*key,day,minute,asset,cap,t.first,t.trigger,t.sale,t.last,
                           "decline" if t.reason=="model" else t.reason,t.qty,t.paid,t.left,
                           t.gross,t.fees,t.slip,t.net))
    files={}
    for stem,header,data in (("days","net",days),("orders","minute asset bp budget filled net",orders),
             ("trades","minute asset budget first trigger sale last reason qty paid left gross fees slip net",trades)):
        file=ROOT/(stem+".csv")
        m.save_csv(file,"arm scenario variant day "+header,data)
        files[stem]=m.digest(file)
    return files


def run():
    scores=c.load()
    records=tape.manifest()
    code=version()
    accounts={(k,sc,"standard"):q.Account(k,sc,diagnostics=False) for k,sc in KEYS}
    simulate(accounts,scores,records)
    verified=original(accounts)
    alt={}
    for k,sc in KEYS:
        daily=accounts[k,sc,"standard"].daily
        omit=tuple(sorted(daily,key=daily.get,reverse=True)[:3])
        alt[k,sc,"ex3"]=q.Account(k,sc,excluded=omit,diagnostics=False)
    simulate(alt,scores,records)
    accounts.update(alt)
    info=evaluate(accounts,scores)
    info.update(files=ledgers(accounts),code=code,verified_legacy_trades=verified)
    m.check(records==tape.manifest() and code==version(),"Changed replay")
    m.atomic(ROOT/"result.json",json.dumps(info,indent=2,allow_nan=False))
    for k,sc in KEYS:
        row=info["scenarios"][sc]["arms"][k]
        print(k,sc,row["standard"]["filled"],row["standard"]["net"],row["ex3"]["net"])


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"replay102.lock") as locked:
        if locked:
            run()
