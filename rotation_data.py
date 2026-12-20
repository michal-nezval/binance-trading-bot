"""Rebuild a 32-pair panel from checked 15-minute spot archives, including trade counts."""
from pathlib import Path

import numpy as np

from exits import WARM,END
from market import STEP
from regime_test import ORIGIN,LAST
from spot_archive import BLIND,HALTS,DAY,checked_month,months
from universe import NAMES

POOL=NAMES+BLIND
PATH=Path("data/rotation.npy")


def build():
    a=np.full((7,len(POOL),(LAST-ORIGIN)//STEP),np.nan)
    for j,symbol in enumerate(POOL):
        for month in months(WARM,END):
            start,end,_,rows=checked_month(symbol,month)
            data=np.asarray([[r[i] for i in (0,1,2,3,4,7,10,8,6)] for r in rows],dtype=float)
            times=np.arange(start,end,STEP)
            times=times[~np.isin(times//DAY*DAY,HALTS)]
            data=data[~np.isin(data[:,0]//DAY*DAY,HALTS)]
            if not np.array_equal(data[:,0],times) or not np.array_equal(data[:,-1],times+STEP-1):
                raise ValueError(f"Bad candle grid for {symbol} {month}")
            o,h,l,c,v,b,n=data[:,1:-1].T
            if not (np.isfinite(data).all() and np.all((o<=h)&(c<=h)&(l>0)&(o>=l)&(c>=l)&
                    (v>=b)&(b>=0)&(n>=0)&(n==np.floor(n))&((n>0)==(v>0)))):
                raise ValueError(f"Bad trade counts or OHLC for {symbol} {month}")
            a[:,j,:][:,(times-ORIGIN)//STEP]=data[:,1:-1].T
        if (j+1)%8==0:
            print(j+1,"pairs",flush=True)
    with PATH.with_suffix(".tmp").open("wb") as file:
        np.save(file,a,allow_pickle=False)
    PATH.with_suffix(".tmp").replace(PATH)


def panel():
    if not PATH.exists():
        build()
    a=np.load(PATH,mmap_mode="r",allow_pickle=False)
    if a.shape!=(7,len(POOL),(LAST-ORIGIN)//STEP):
        raise ValueError("Rebuild the rotation panel")
    return a


if __name__=="__main__":
    build()
