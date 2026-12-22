"""Reconcile five-minute alternatives with the earlier print-by-print simulator."""
from collections import Counter
from decimal import Decimal
import json

import numpy as np

import fills93 as f
import market92 as m
from prints81 import execute
from sequence67 import consume
from tape71 import tape

OUT=m.BASE/"reports/signals93"
SAMPLE=("2025-06-29","2025-07-12","2025-08-13","2025-09-10",
        "2025-10-10","2025-11-17","2025-12-24","2026-01-21")


def exact_leg(stream,start,until,remaining,share,buy):
    """Resolve disagreements about the final print without floating-point sums."""
    times,qty,quote=stream
    pays,gets=(quote,qty) if buy else (qty,quote)
    lo,hi=np.searchsorted(times,[start*f.MINUTE,until*f.MINUTE])
    total=Decimal(0)
    first=last=-1
    for k in range(lo,hi):
        spent=Decimal(str(pays[k]))*share
        received=Decimal(str(gets[k]))*share
        take=min(spent,remaining)
        total+=received if take==spent else received*take/spent
        remaining-=take
        first=int(times[lo])
        last=int(times[k])
        if not remaining:
            break
    return total,first,last


def resolve(streams,scenario,start,sale):
    _,share,slip=f.PLAN["scenarios"][scenario]
    fraction=Decimal(str(share))
    cost=(1+Decimal(str(slip)))*(1+Decimal(str(f.PLAN["fee"])))
    qty,_,_=exact_leg(streams[0],start,start+1,Decimal(str(f.TICKET))/cost,fraction,True)
    return exact_leg(streams[1],sale,1440,qty,fraction,False)


def load(day,asset,index):
    p=m.target(day,0,asset,"raw",quote="USDC")
    h,n=index[day,asset]
    ref,_=m.candles(day,asset)
    m.check(n==int(ref[:,6].sum()),"Wrong indexed count")
    prints=tape(dict(path=p,sha=h,asset=asset,day=day),ref)
    return prints,ref[:,3]


def compare_prints(prints,close):
    stats=Counter()
    market=f.Market(prints,close)
    streams=[tuple(prints[prints[:,4]==side,k] for k in (3,1,2)) for side in (0,1)]
    for scenario in f.PLAN["scenarios"]:
        delay,share,buy,sell=f.rates(scenario)
        out=market.alternatives(scenario)
        entry=out.entry
        for i,decision in enumerate(f.DECISIONS):
            start=int(decision)+delay
            ref=consume(streams[0],start,start+1,f.TICKET/buy,share,True)
            stats["orders"]+=1
            if ref is None:
                m.check(entry.paid[i]==entry.qty[i]==0 and np.isnan(out.net[i]).all(),"Invented purchase")
                stats["missed"]+=1
                continue
            spent,qty,begin,done=ref
            np.testing.assert_allclose([entry.paid[i],entry.qty[i]],[spent*buy,qty],atol=1e-10,rtol=1e-10)
            m.check((entry.fills.first_us[i],entry.fills.last_us[i])==(begin,done),"Wrong entry timestamps")
            stats["partial" if spent*buy<f.TICKET-1e-8 else "full"]+=1
            stop=next((k+1 for k in range(start,f.END) if close[k]<=spent/qty*(1-f.PLAN["stop"])),f.END)
            m.check(entry.deadline[i]==stop,"Mismatched risk trigger")
            if stop<f.END:
                stats["risk_before_close"]+=1
            # First sale, a one-hour request and the daily liquidation deadline.
            for j in sorted({i,min(i+11,len(f.SALES)-1),len(f.SALES)-1}):
                when=min(int(f.SALES[j]),stop)
                m.check(out.decision[i,j]==when,"Wrong sale time")
                leg=consume(streams[1],when+delay,1440,qty,share,False)
                sold,value,first,last=leg if leg else (0.,0.,-1,-1)
                times=out.sale.first_us[i,j],out.sale.last_us[i,j]
                if times!=(first,last):
                    exact,begin,finish=resolve(streams,scenario,start,when+delay)
                    m.check(times==(begin,finish),"Wrong exit timestamps versus Decimal")
                    m.check(abs(out.sale.got[i,j]-float(exact))<1e-8,"Wrong exact proceeds")
                    stats["legacy_timestamp_disagreements"]+=1
                    stats["legacy_different_exit_minute"]+=int(finish//f.MINUTE!=last//f.MINUTE)
                np.testing.assert_allclose([out.left[i,j],out.net[i,j]],[qty-sold,value*sell-spent*buy],
                                           atol=1e-8,rtol=1e-10)
                stats["sales"]+=1
            if i%3==0:
                # Model 81 had its own selling rule and allowed entries every 15 minutes.
                prior,detail=execute((close,streams),i//3,f.TICKET,scenario)
                j=(int(detail[3])-delay-1)//f.STEP
                m.check(out.decision[i,j]+delay==detail[3],"Wrong legacy sell minute")
                np.testing.assert_allclose([out.left[i,j],out.sale.got[i,j],out.net[i,j]],
                                           [prior[5],prior[6],prior[7]],atol=1e-8,rtol=1e-10)
                stats["legacy"]+=1
    return stats


def run():
    files=("audit_fills93.py","fills93.py","prints81.py","sequence67.py","tape71.py",
           "intraday40.py","plan40.json","stop79.py")
    version={name:m.digest(m.BASE/name) for name in files}
    index=m.inventory()
    result=[]
    counts=Counter()
    for day,asset in zip(SAMPLE,m.ASSETS,strict=True):
        x,c=load(day,asset,index)
        values=compare_prints(x,c)
        result.append(dict(asset=asset,day=day,raw=index[day,asset][0],prints=len(x),counts=values))
        counts.update(values)
        print(day,asset,len(x),dict(values),flush=True)
    m.check(all(m.digest(m.BASE/name)==h for name,h in version.items()),"Changed code")
    OUT.mkdir(exist_ok=True,parents=True)
    report=dict(counts=counts,sources=version,sample=result)
    m.atomic(OUT/"execution.json",json.dumps(report,indent=2))
    print(dict(counts))


if __name__=="__main__":
    m.lower_priority()
    run()
