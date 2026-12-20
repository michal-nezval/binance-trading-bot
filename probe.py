"""Screen low/close triggers during development. Not an out-of-sample test."""
import numpy as np
from engine import Costs
from explore import load, summary
def test(ohlc, drop, duration, k=1, delay=0, stop=0, costs=Costs(), group=1, mode="low"):
    op, hi, lo, cl=ohlc
    ref=np.roll(cl,k,axis=1)
    mask=(lo if mode=="low" else cl) <= ref * (1-drop)
    mask[:,:k]=False
    valid=mask.sum(0)>=group
    valid[np.arange(len(valid))%96 >= 91-delay]=False
    pnl=np.zeros(len(valid)//96)
    count=0
    last=-1
    for i in np.flatnonzero(valid):
        if i//96==last:continue
        last=i//96
        a=np.flatnonzero(mask[:,i])
        entry=i+1+delay
        end=min(entry+duration,(last+1)*96-1)
        px=op[a,entry]
        sell=op[a,end]
        if stop:
            for j in range(len(a)):
                hits=np.flatnonzero(lo[a[j],entry:end]<px[j]*(1-stop))
                if len(hits):
                    sell[j]=min(px[j]*(1-stop),op[a[j],entry+hits[0]])
        ret=sell*costs.sell/(px*costs.buy)-1
        pnl[last]=sum(ret)/max(4,len(a))
        count+=len(a)
    return pnl,count

if __name__=="__main__":
    o=load("2022-01","2024-01")
    for mode in ["low","close"]:
        for k in [1,4]:
            for drop in [.03,.04,.05,.06,.08]:
                d,n=test(o,drop,12,k,mode=mode)
                print(mode,k,drop,n,np.count_nonzero(d),np.round(summary(d)*100,1),"delay",round(summary(test(o,drop,12,k,1,mode=mode)[0])[0]*100,1))
