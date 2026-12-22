"""Post-test diagnostics for 95. No parameter tuning, fitting or trading."""
from collections import Counter
import json
import math
import numpy as np

import review95 as review
from review95 import a,m,replay,q,tape


EXITS=(*a.ARMS,"first","hour")


def fixed(kind,t,state):
    """Diagnostic controls exit at the first opportunity or at one hour."""
    m.check(kind in ("first","hour"),"Unknown exit")
    age=round(math.expm1(float(state[0,0])))
    return (1. if kind=="first" or age>=60 else -1.,.5,.5)


def run_accounts(archive,records,scores):
    accounts={(buyer,exit_,scenario):q.Account(buyer,scenario,diagnostics=False)
              for buyer in a.ARMS for exit_ in EXITS for scenario in q.o.SCENARIOS}
    for j,day in enumerate(tape.TEST):
        if day in a.SPEC["sell_folds"]:
            models=replay.seller_models(day)
        d=a.DAYS.index(day)
        markets={}
        def market(k):
            if k not in markets:
                asset=m.ASSETS[k]
                dst=tape.path(day,asset)
                markets[k]=tape.read(dst,day,asset,records[dst.name])
            return markets[k]
        for (buyer,exit_,_),account in accounts.items():
            def forecast(k,t,state):
                if exit_ in a.ARMS:
                    ids=np.atleast_1d(replay.data.index(d,t,k))
                    return tuple(float(x[0]) for x in replay.fit.predict(archive,models,exit_,ids,state))
                return fixed(exit_,t,state)
            account.day(day,*(x[j] for x in scores[buyer]),market,forecast)
    return accounts


def stops(ledger):
    by_reason=Counter()
    totals=Counter()
    for *_,trade in ledger:
        by_reason[trade.reason]+=1
        totals[trade.reason]+=trade.net
    return dict(counts=dict(by_reason),net=dict(totals))


def run():
    result=replay.OUT/"result.json"
    original=a.ready94.load(result)
    m.check(a.ready94.load(replay.OUT/"review.json")["result"]==m.digest(result)
            and original["code"]==replay.version() and original["training"]==replay.checked()
            and original["tape"]==m.digest(tape.OUT/"manifest.json"),"Unreviewed source")
    accounts=run_accounts(replay.data.Archive(),tape.manifest(),replay.predictions())
    report={}
    for (buyer,exit_,scenario),account in accounts.items():
        s=account.summary()
        if buyer==exit_:
            ref=original["scenarios"][scenario]["arms"][buyer]["standard"]
            m.check(all(ref[k]==v for k,v in s.items()),"Original result not reproducible")
        report.setdefault(scenario,{}).setdefault(buyer,{})[exit_]=dict(**s,exits=stops(account.ledger))
        print(scenario,buyer,exit_,s["filled"],round(s["gross"],2),round(s["net"],2),s["halt"])
    info=dict(source=m.digest(result),code=m.digest(m.BASE/"attribution96.py"),scenarios=report)
    m.atomic(replay.OUT/"attribution96.json",json.dumps(info,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
