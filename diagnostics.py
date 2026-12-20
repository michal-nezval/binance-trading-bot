"""Exploration only. Use audit.py for the definitive chronological replay."""
import numpy as np
from explore import load
from market import STEP, stamp

op,hi,lo,cl=load('2022-01','2026-12')
n=op.shape[1]
days=n//96
idx=np.arange(n)
years=[(stamp(str(y)+'-01-01')-stamp('2022-01-01'))//STEP//96 for y in range(2022,2028)]
def lag(x,k):
    y=np.roll(x,k,axis=-1)
    y[:,:k]=np.nan
    return y
def perf(sig, wait=1, hold=16, stop=.08, confirm=None, risk=.6, cap=.2):
    if confirm is not None:
        sig = sig & np.roll(confirm,-wait,axis=1)
    active=np.flatnonzero(sig.any(0)&(idx%96+wait+1<92))
    active=active[np.r_[True,np.diff(active//96)>0]] if len(active) else active
    a,b=np.nonzero(sig[:,active])
    t=active[b]+1+wait
    e=np.minimum(t+hold,t//96*96+95)
    buy=op[a,t]
    sell=op[a,e]
    if stop:
        window=t[:,None]+np.arange(hold)
        window=np.minimum(window,e[:,None]-1)
        hits=lo[a[:,None],window]<buy[:,None]*(1-stop)
        first=window[np.arange(len(t)),np.argmax(hits,axis=1)]
        sell=np.where(hits.any(1),np.minimum(op[a,first],buy*(1-stop)),sell)
    ret=sell*.9985005/(buy*1.0015005)-1
    weights=np.minimum(cap,risk/np.bincount(b)[b])
    pnl=np.bincount(t//96,weights=ret*weights,minlength=days)
    return pnl
def summary(pnl):
    returns=[np.prod(1+pnl[l:r])-1 for l,r in zip(years,years[1:])]
    curve=np.cumprod(np.r_[1,1+pnl])
    print(f"{np.count_nonzero(pnl):4}",*(f"{r:5.1%}" for r in returns),f"all {curve[-1]-1:+6.1%} DD {np.max(1-curve/np.maximum.accumulate(curve)):5.1%} ex3 {np.prod(1+np.sort(pnl)[:-3])-1:6.1%}")
if __name__=="__main__":
 for label,metric in [('wick',lo/op-1),('close',cl/op-1),('hour',cl/lag(cl,4)-1),('4h',cl/lag(cl,16)-1),('rise',1-cl/op),('rise1h',1-cl/lag(cl,4))]:
    for k in [.04,.06,.08,.10]:
        print(label,k)
        for aux in [None,cl>op,cl<op]:
            summary(perf(metric<-k,confirm=aux))
