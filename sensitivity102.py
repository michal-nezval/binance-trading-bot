"""Post-test sensitivity to the largest day and within-minute buy execution."""
from copy import copy
import json
import math
import numpy as np

import replay102 as r
from replay102 import ARMS,DAYS,ROOT,c,m,o,tape,q,a


DAY="2025-10-10"
MODES=("original","after10s","distributed")


class Entry:
    def __init__(self,source,mode):
        m.check(mode in MODES,"Unknown entry assumption")
        self.source=source
        self.mode=mode

    def take(self,start,until,cap,share):
        m.check(until==start+1 and np.ndim(start)==0,"Expected one entry minute")
        side=self.source
        if self.mode=="after10s":
            shifted=copy(side)
            shifted.boundaries=side.boundaries.copy()
            shifted.boundaries[start]=np.searchsorted(side.times,start*o.f.MINUTE+10_000_000)
            return shifted.take(start,until,cap,share)
        fill=side.take(start,until,cap,share)
        if self.mode=="original" or not fill.used:
            return fill
        # An alternative schedule spreads volume proportionally over the entire
        # delayed minute, with identical total spend and the same 1% upper limit.
        l,h=side.boundaries[start:until+1]
        quote=side.amount[h]-side.amount[l]
        base=side.other[h]-side.other[l]
        qty=fill.used*(float(base)/float(quote))
        return o.f.Fill(fill.used,qty,fill.first_us,side.times[h-1])


def run():
    info=a.ready94.load(ROOT/"result.json")
    audit=a.ready94.load(ROOT/"audit.json")
    m.check(info["code"]==r.version() and audit["result"]==m.digest(ROOT/"result.json"),"Unverified replay")
    scores=c.load()
    files=tape.manifest()
    accounts={(k,mode,omit):q.Account(k,"normal",excluded=(DAY,) if omit else (),diagnostics=False)
              for k in ARMS for mode in MODES for omit in (False,True)}
    blank=np.zeros((o.N,len(m.ASSETS)))
    for j,day in enumerate(DAYS):
        cache={}
        def raw(k):
            if k not in cache:
                cache[k]=tape.read(day,m.ASSETS[k],files)
            return cache[k]
        def sale(k,t,state):
            elapsed=round(math.expm1(float(state[0,0])))
            return (1. if r.exit_at(raw(k).close,t,elapsed) else -1.,.5,.5)
        for (arm,mode,_),acc in accounts.items():
            def market(k):
                result=copy(raw(k))
                result.buy=Entry(result.buy,mode)
                return result
            acc.day(day,scores[arm][j],blank,blank,market,sale)
    stats={}
    for arm in ARMS:
        ref=info["scenarios"]["normal"]["arms"][arm]["standard"]
        m.check(r.summary(accounts[arm,"original",False])==ref,"Original path changed")
        stats[arm]={}
        for mode in MODES:
            full=accounts[arm,mode,False]
            omit=accounts[arm,mode,True]
            entry=dict(full=r.summary(full),without=r.summary(omit),event_net=full.daily[DAY])
            stats[arm][mode]=entry
            print(arm,mode,*(round(v,3) for v in (entry["full"]["net"],entry["event_net"],entry["without"]["net"])))
    output=dict(omitted=DAY,observed=audit["result"],code=m.digest(m.BASE/"sensitivity102.py"),arms=stats)
    m.atomic(ROOT/"sensitivity.json",json.dumps(output,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
