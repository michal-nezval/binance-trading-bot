"""BTC timing on normal labels, historical matched controls and the common account replay."""
from pathlib import Path
import numpy as np
from timing45 import (OUT, LEFT, RIGHT, DAY, BTC, LAST, verify, stamp, dataset, labels, inputs, sources,
                      save_csv, score)
from intraday40 import rates
from replay40 import replay
from verify40 import main as audit
from attribution44 import SPAN, intervals, evaluate


def controls(net,scale):
    if (net.shape!=scale.shape or len(net)<=SPAN or np.any(scale<=0)
            or not np.isfinite(net).all() or not np.isfinite(scale).all()):
        raise ValueError("Invalid history")
    def prior(values):
        return np.lib.stride_tricks.sliding_window_view(values[:-1],SPAN,axis=0)
    log = np.log(scale)
    distance = np.abs(prior(log)-log[SPAN:,:,None])
    # Most recent first for ties. Stable sorting only on past volatility.
    ids = np.argsort(distance[:,:,::-1],axis=2,kind="stable")[:,:,:7]
    same = prior(net)
    return same.mean(2),np.take_along_axis(same[:,:,::-1],ids,axis=2).mean(2)


def compare(out,eligible=None):
    meta = verify()
    t,x,y = dataset(meta,"USDC")
    f,g = labels(meta,t,y)
    _,scale = inputs(x)
    with np.load(out/"scores.npz",allow_pickle=False) as archive:
        days = archive["t"]
        pred = archive["USDC"][:,:,BTC]
    np.testing.assert_array_equal(days,np.arange(LEFT,RIGHT,DAY,dtype=np.int64))
    np.testing.assert_array_equal(t[-len(days)-SPAN:],np.arange(LEFT-SPAN*DAY,RIGHT,DAY,dtype=np.int64))
    net = y[-len(days)-SPAN:,:,BTC]
    prior,matched = controls(net,scale[-len(days)-SPAN:])
    actual = net[SPAN:]
    frac,gross = f[-len(days):,:,BTC],g[-len(days):,:,BTC]
    np.testing.assert_allclose(score(frac,gross),actual,atol=1e-8)
    _,_,buy,sell = rates("normal")
    forecast = (pred+10000.)*buy/sell-10000.
    allowed = np.ones_like(pred,dtype=bool) if eligible is None else eligible(days)[2]
    if np.any((pred>0)&~allowed):
        raise ValueError("Ineligible proposal")
    rows,bins = [],[]
    periods = (("all",days>=LEFT),("2025",days<stamp("2026-01-01")),("2026",days>=stamp("2026-01-01")))
    for label,valid in periods:
        use = (pred[valid]>0)
        if use.any():
            metrics = {"net":actual,"prior":prior,"matched":matched,"vs_prior":actual-prior,"vs_matched":actual-matched}
            daily = np.column_stack([use.sum(axis=1),*[(v[valid]*use).sum(axis=1) for v in metrics.values()]])
            mean,bounds,n = intervals(daily)
            for k,m,(l,h) in zip(metrics,mean,bounds.T):
                rows.append([label,k,int(use.sum()),int(use.any(1).sum()),m,l,h,n])
        else:
            rows.append([label,"no_signals",0,0,None,None,None,0])
        ranked = np.flatnonzero(allowed & valid[:,None])
        ranked = ranked[np.argsort(pred.ravel()[ranked],kind="stable")]
        for i,idx in enumerate(np.array_split(ranked,10),1):
            w = frac.ravel()[idx]
            bins.append([label,i,len(idx),pred.ravel()[idx].min(),pred.ravel()[idx].max(),
                         np.average(forecast.ravel()[idx],weights=w),np.average(gross.ravel()[idx],weights=w),
                         actual.ravel()[idx].mean()])
    save_csv(out/"timing.csv","period metric signals days mean_bp p025 p975 valid_draws",rows)
    save_csv(out/"deciles.csv","period decile count min_score max_score gross_prediction_bp gross_actual_bp net_per_order_bp",bins)


def main():
    replay(OUT,sources())
    compare(OUT)
    evaluate((("45",OUT),),OUT/"attribution")
    audit(OUT)


if __name__=="__main__":
    main()
