"""Exploratory test of pressure already visible before the first alert. No future daily totals."""
import json
import numpy as np
import audit124 as audit
from replay124 import ROOT,CLOCK,model,a,m,u,o


def trailing(index,n):
    # All hypothetical entries used in the count have already bought, and neither future
    # stops nor eventual sales decide whether the first distress alert enters this list.
    hits=np.zeros((n,o.N),dtype=np.int64)
    np.add.at(hits,(index[:,0],index[:,3]),1)
    prior=np.pad(np.cumsum(hits,axis=1),((0,0),(1,0)))[:,:-1]
    return prior-np.pad(prior,((0,0),(12,0)))[:,:o.N]


def bounds(days,pnl):
    n=len(CLOCK)
    avg=model.by_day(days,pnl,n)
    return model.bootstrap(avg/len(np.unique(days)),np.zeros(n))["vs_cash"]


def run():
    info=a.ready94.load(ROOT/"audit.json")
    m.check(info["source"]==m.digest(ROOT/"result.json") and
            info["code"]==m.digest(m.BASE/"audit124.py"),"Wrong verification")
    _,_,ix,_,y,scores=audit.read()
    pressure=trailing(ix,len(a.DAYS))
    active=ix[:,0]>=u.START
    di,_,_,t=ix[active].T
    days=di-u.START
    delta=y[active,2]-y[active,3]
    sell=scores[:,3]>0
    cutoff=np.full(len(CLOCK),-1)
    periods={}
    for train,_,test in u.folds():
        # One previous-training-only 90th percentile across eligible five-minute clocks.
        level=int(np.quantile(pressure[train,1:],.90,method="higher"))
        cutoff[test.start-u.START:test.stop-u.START]=level
        periods[a.DAYS[test.start]]=level
    m.check((cutoff>=0).all(),"Missing cutoff")
    high=pressure[di,t]>cutoff[days]
    results={}
    for name,mask in (("high",high),("ordinary",~high)):
        selected=mask&sell
        results[name]=dict(alerts=int(mask.sum()),sales=int(selected.sum()),days=len(np.unique(days[selected])),
            stop_rate=float(y[active,0][mask].mean()),gain_per_selected=float(delta[selected].mean()),
            selected_vs_hold=bounds(days,delta*selected),all_vs_hold=bounds(days,delta*mask),
            selected_vs_all=bounds(days,delta*(selected.astype(float)-mask)))
    report=dict(code=m.digest(m.BASE/"intensity124.py"),audit=m.digest(ROOT/"audit.json"),
                levels=periods,groups=results)
    m.atomic(ROOT/"intensity.json",json.dumps(report,indent=2,allow_nan=False))
    print(report)


if __name__=="__main__":
    m.lower_priority()
    run()
