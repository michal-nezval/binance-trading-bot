"""Screen the economic scale of an unchanged bid/ask pair. No assumption of execution."""
import json
import numpy as np

import model95 as a
from model95 import m,o


ROOT=m.BASE/"reports/spread101"


def minimum_bp(buy,sell):
    """If the midpoint spread is z, the ask/bid ratio is (2+z)/(2-z)."""
    m.check(buy>=1 and 0<sell<=1,"Invalid costs")
    return 20000*(buy-sell)/(buy+sell)


def summary(bp,threshold):
    m.check(bp.ndim==2 and len(bp)%288==0 and np.isfinite(bp).any() and
            np.all(bp[np.isfinite(bp)]>0) and not np.isinf(bp).any(),"Bad spread panel")
    # Outward rounding around the observed float32 spread. Include possible ties separately.
    low=np.nextafter(bp,np.float32(-np.inf)).astype(float)
    high=np.nextafter(bp,np.float32(np.inf)).astype(float)
    def counts(mask):
        return dict(pair_times=int(mask.sum()),times=int(mask.any(1).sum()),
                    days=int(mask.reshape(len(bp)//288,-1).any(1).sum()))
    found=low>threshold
    borderline=(high>threshold)&~found
    return dict(observed=counts(np.isfinite(bp)),above=counts(found),uncertain=counts(borderline),
                median=float(np.nanmedian(bp)),p99=float(np.nanquantile(bp,.99)),maximum=float(np.nanmax(bp)))


def run():
    ready=a.verified()
    valid,_=a.ready94.book_inputs()
    path=a.book.ROOT/"book.npz"
    with np.load(path,allow_pickle=False) as z:
        bp=z["x"][:,:,a.book.FIELDS.index("spread_bp")]
    m.check(bp.dtype==np.float32 and int(np.isfinite(bp).sum())==valid,"Spread data missing")
    fee=o.f.PLAN["fee"]
    thresholds={"fees":minimum_bp(1+fee,1-fee),"normal":minimum_bp(*o.f.rates("normal")[2:])}
    out={}
    for label,threshold in thresholds.items():
        out[label]=dict(minimum=threshold,universe=summary(bp,threshold),
                        assets={asset:summary(bp[:,j:j+1],threshold) for j,asset in enumerate(m.ASSETS)})
        print(label,out[label]["universe"])
    m.check(ready==a.verified(),"Changed source")
    ROOT.mkdir(exist_ok=True,parents=True)
    result=dict(ready=ready,inputs=m.digest(path),code=m.digest(m.BASE/"spread101.py"),
                days=len(a.DAYS),scenarios=out)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
