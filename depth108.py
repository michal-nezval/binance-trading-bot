"""Observed book liquidity at the signal. Never supplies future execution prices."""
import numpy as np
import book94 as book
from execution108 import ROOT,m,a,o


def levels(x):
    m.check(x.shape==(20,),"Bad book")
    if np.isnan(x).all():
        return None
    m.check(np.isfinite(x).all() and (x>0).all(),"Partial book")
    ask,aq,bid,bq=x.reshape(5,4).T
    m.check((np.diff(ask)>0).all() and (np.diff(bid)<0).all() and bid[0]<ask[0],"Bad market")
    return [float(v) for v in (20000*(ask[0]-bid[0])/(ask[0]+bid[0]),ask[0],bid[0],
             ask[0]*aq[0],bid[0]*bq[0],ask@aq,bid@bq)]


def run(events):
    a.ready94.book_inputs()
    days,source,edits=book.plans(False)
    m.check(tuple(days[1:])==tuple(events),"Books and signals cover different days")
    rows=[]
    with np.load(book.ROOT/"book.npz",allow_pickle=False) as z:
        clocks=z["t"]
        panel=z["x"]
    for day,item in events.items():
        ev=item["signal"]
        if not ev:
            continue
        asset,minute=ev["asset"],ev["immediate"]
        at=m.stamp(day)+minute*60000
        i=int(np.searchsorted(clocks,at))
        m.check(clocks[i]==at,"Clock mismatch")
        key=day,asset
        raw=book.merge(day,asset,source[key],edits[key])[0][minute//5-1]
        point=book.predictors(np.array([at],dtype=np.int64),raw[None])[0,:len(book.BASE)]
        np.testing.assert_array_equal(point,panel[i,m.ASSETS.index(asset),:len(book.BASE)])
        values=levels(raw)
        rows.append([day,asset,minute,int(bool(values)),*(values or [""]*7)])
    m.save_csv(ROOT/"depth.csv","day asset minute valid spread_bp ask bid ask1_quote bid1_quote ask5_quote bid5_quote",rows)
    good=np.array([row[4:] for row in rows if row[3]],dtype=float)
    result=dict(days=len(rows),available=len(good),missing=[row[0] for row in rows if not row[3]],
                digest=m.digest(ROOT/"depth.csv"))
    if len(good):
        result.update(median_bp=float(np.median(good[:,0])),max_bp=float(good[:,0].max()),
            median_ask5=float(np.median(good[:,5])),median_bid5=float(np.median(good[:,6])),
            ask1_full=int((good[:,3]>=o.f.TICKET).sum()),ask5_full=int((good[:,5]>=o.f.TICKET).sum()),
            bid5_full=int((good[:,6]>=o.f.TICKET).sum()))
    return result
