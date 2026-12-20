"""Quick screen of minute shocks on the development period only."""
import numpy as np
from minute_spot import load, DEV, START, SPLIT
from engine import Costs
from flow_screen import trailing


def past(x,n):
    return np.r_[np.full(n,np.nan),x[:-n]]


def first(t,window):
    last=-window
    chosen=[]
    for i in t:
        if i>=last+window:
            chosen.append(i)
            last=i
    return np.array(chosen,dtype=np.int64)


def features(a):
    op,hi,lo,cl,base,v,trades,buy=a
    avg=past(trailing(v[None,:],60)[0],1)/60
    ratio=v/np.maximum(avg,1)
    share=buy/np.maximum(v,1)
    return ratio,share,(cl-lo)/np.maximum(hi-lo,1e-10)


def screen(a):
    op,hi,lo,cl,base,v,trades,buy=a
    ratio,share,strength=features(a)
    for window in (1,5,15):
        r=cl/past(cl,window)-1
        for threshold in (.01,.02,.03,.04,.05):
            hits=(r<=-threshold)&(ratio>=4)&(np.arange(len(r))%1440<1318)
            t=first(np.flatnonzero(hits),122)
            if not len(t):
                continue
            print(window,threshold,len(t),end=' ')
            for hold in (5,30,120):
                pnl=op[t+2+hold]*Costs().sell/(op[t+2]*Costs().buy)-1
                print(f"{pnl.mean():+.2%}/{np.sort(pnl)[:-3].sum()/len(t):+.2%}",end=' ')
            print()


if __name__=="__main__":
    for asset in DEV:
        print(asset)
        screen(load(asset,START,SPLIT))
