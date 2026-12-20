"""Compare BTC timing forecasts on identical clocks, with and without futures data."""
import numpy as np
from pressure46 import OUT,BASE,extra,sources
from timing45 import (BTC,LEFT,RIGHT,DAY,END,PLAN,months,save_csv,stamp,verify,labels,dataset)
from intraday40 import rates
from attribution44 import evaluate,intervals
from replay40 import replay
from verify40 import main as audit
from review45 import compare


def common():
    meta = verify()
    t,_,y = dataset(meta,"USDC")
    f,g = labels(meta,t,y)
    days = np.arange(LEFT,RIGHT,DAY,dtype=np.int64)
    np.testing.assert_array_equal(t[-len(days):],days)
    size,actual = f[-len(days):,:,BTC],g[-len(days):,:,BTC]
    _,_,valid = extra(days)
    _,_,buy,sell = rates("normal")
    forecasts = {}
    for path in (BASE,OUT):
        with np.load(path/"scores.npz",allow_pickle=False) as data:
            np.testing.assert_array_equal(data["t"],days)
            p = data["USDC"][:,:,BTC]
        if path==OUT and np.any(p[~valid]!=0):
            raise ValueError("Ineligible decision")
        forecasts[path] = (p+10000.)*buy/sell-10000.
    rows = []
    for label,dates in (("all",days>=LEFT),("2025",days<stamp("2026-01-01")),("2026",days>=stamp("2026-01-01"))):
        w = (valid*size)[dates]
        old,new = [np.abs(forecasts[path][dates]-actual[dates]) for path in (BASE,OUT)]
        zero = np.abs(actual[dates])
        losses = [zero,old,new,old-new,zero-new]
        summed = np.column_stack([w.sum(axis=1),*[(loss*w).sum(axis=1) for loss in losses]])
        avg,bounds,n = intervals(summed)
        for name,value,(low,high) in zip(("zero","45","46","45_minus_46","zero_minus_46"),avg,bounds.T):
            rows.append([label,name,int(np.count_nonzero(w)),value,low,high,n])
    save_csv(OUT/"errors.csv","period forecast eligible_fills weighted_mae_bp p025 p975 draws",rows)


def main():
    replay(OUT,sources())
    compare(OUT,eligible=extra)
    common()
    evaluate((("46",OUT),),OUT/"attribution")
    audit(OUT)


if __name__=="__main__":
    main()
