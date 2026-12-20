"""First unusually weak response relative to an asset's own trailing BTC sensitivity."""
import csv
import math

import numpy as np

from btc_lead import excluded,execution_bars,STOP,OUT as LEAD
from daily_policy import SYMBOLS
from exits import MARKETS,Exit,fill
from market import utc,stamp
from minute_spot import MINUTE,END
from regime_minute import month
from report import save_csv
from spot_archive import DAY,months

OUT=LEAD/"response"
NAMES=("BTC",)+SYMBOLS
WINDOW=1440
START="2021-02"


def impulses(btc):
    """Five minutes of BTC price movement and aggressive volume, up to 19:30 UTC."""
    d=np.arange(65,min(len(btc),STOP)+1)
    if not np.isfinite(btc[:STOP]).all():
        raise ValueError("Missing BTC history")
    moves=btc[d-1,3]/btc[d-6,3]-1
    vol,buy=np.pad(btc[:STOP,[5,7]].T.cumsum(1),((0,0),(1,0)))
    turnover=vol[d]-vol[d-5]
    usual=(vol[d-5]-vol[d-65])/12
    buys=buy[d]-buy[d-5]
    active=(usual>0)&(turnover>=2*usual)
    up=(moves>=.005)&(buys>.55*turnover)
    down=(moves<=-.005)&(buys<.45*turnover)
    for i in np.flatnonzero(active&(up|down)):
        yield int(d[i]),"up" if up[i] else "down",turnover[i]/usual[i],buys[i]/turnover[i]


def response(prices,d):
    """Fit 288 disjoint five-minute returns ending just before the current move."""
    if not 65<=d<=STOP or prices.shape[0]!=5:
        raise ValueError("Invalid signal dimensions")
    end=WINDOW+d
    c=prices[:,end-1446:end:5]
    if c.shape!=(5,290) or not np.isfinite(c).all() or np.min(c)<=0:
        raise ValueError("Incomplete price history")
    returns=np.diff(np.log(c),axis=1)
    x=returns[:,:-1]
    centered=x-x.mean(axis=1,keepdims=True)
    ss=np.sum(centered**2,axis=1)
    if ss[0]<=1e-16:
        return None
    cov=centered[1:]@centered[0]
    beta=cov/ss[0]
    corr=cov/np.sqrt(ss[0]*np.maximum(ss[1:],1e-16))
    sigma=np.sqrt(np.sum((centered[1:]-beta[:,None]*centered[0])**2,axis=1)/286)
    move=returns[:,-1]
    predicted=x[1:].mean(axis=1)+beta*(move[0]-x[0].mean())
    gap=predicted-move[1:]
    valid=(corr>=.5)&(beta>0)&(beta<=2.5)&(sigma>1e-8)&(gap>=.006)&(gap>=2*sigma)
    if not valid.any():
        return None
    z=gap/np.maximum(sigma,1e-8)
    i=int(np.argmax(np.where(valid,z,-np.inf)))
    return (i+1,1+int(np.argmin(move[1:])),move[0],move[i+1],predicted[i],gap[i],
            beta[i],corr[i],sigma[i],z[i])


def capacity(series,d):
    k=WINDOW+d//15*15
    volumes=series[k-WINDOW:k,5].reshape(96,15).sum(axis=1)
    if not np.isfinite(volumes).all() or (volumes<0).any():
        raise ValueError("Unknown preceding volumes")
    return min(.01*np.quantile(volumes,.25),.02*volumes[-1]/15)


def detect(raw):
    seen=set()
    for d,kind,ratio,share in impulses(raw[0,WINDOW:]):
        if kind in seen:
            continue
        outcome=response(raw[:,:,3],d)
        if outcome is None:
            continue
        seen.add(kind)
        yield d,kind,ratio,share,outcome
        if len(seen)==2:
            return


def days():
    blocked=excluded()
    with (LEAD/"fall/turn/2021_differences.csv").open(encoding="utf-8") as file:
        old={stamp(r["time_utc"][:10]) for r in csv.DictReader(file)}
    blocked.update(old|{d+DAY for d in old})
    prev=None
    for m in months(START,END):
        data=np.stack([month(a,m) for a in NAMES])
        for off in range(0,data.shape[1],WINDOW):
            day=stamp(m+"-01")+off*MINUTE
            now=data[:,off:off+WINDOW]
            if prev is not None and day not in blocked:
                yield day,np.concatenate([prev,now],axis=1)
            prev=now
        if m.endswith("-12"):
            print("Checked through",m,flush=True)


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    decisions,ledger=[],[]
    for day,raw in days():
        for d,kind,ratio,share,outcome in detect(raw):
            j,weak,*features=outcome
            t=day+d*MINUTE
            caps=[capacity(series,d) for series in raw]
            decisions.append([kind,t,utc(t),NAMES[j],NAMES[weak],ratio,share,*features,*caps])
            for i,asset in enumerate(NAMES):
                bars=execution_bars(raw[i,WINDOW:],d)
                for mode in MARKETS:
                    for hold in (30,210):
                        policy=Exit("impulse",hold=hold+mode.delay if hold==210 else hold)
                        marks,trade=fill(bars,125.,caps[i],policy,mode)
                        qty,paid,price,sold,last,reason,left=trade
                        if left or not math.isclose(sold-paid,marks[-1],abs_tol=1e-8):
                            raise ValueError("Unsettled signal")
                        ledger.append([kind,t,utc(t),mode.label,hold,asset,int(i==j),int(i==weak),
                                       paid,price,last,reason,sold-paid])
    save_csv(OUT/"signals.csv","direction t decision_utc asset weakest volume_ratio buyer_share btc_move "
             "asset_move prediction gap beta corr sigma z "+" ".join(NAMES),decisions)
    save_csv(OUT/"matched.csv","direction t decision_utc market hold asset picked weakest paid price "
             "last_minute reason net",ledger)
    print(len(decisions),"events",len(ledger),"individual scenarios")


if __name__=="__main__":
    run()
