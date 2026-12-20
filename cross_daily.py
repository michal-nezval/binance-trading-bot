"""Walk-forward selection among 32 spot pairs. The 15m stage is a screen, not an execution model."""
import math
from pathlib import Path
import numpy as np

from daily_policy import SLOTS
from daily_shock import quarantined
from engine import Costs
from market import STEP,stamp,utc
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from rotation_data import POOL,panel
from spot_archive import DAY,months,following

OUT=Path("reports/daily/cross")
START=stamp("2022-07-01")
HISTORY=365
HORIZON=14
WIDTHS=(4,8,32)
POLICIES=("first","daily","signal","leader","laggard")


def features(hist,slot):
    """hist ends immediately before a decision. Assets are in a fixed order with BTC first."""
    if hist.shape!=(7,len(POOL),97) or not np.isfinite(hist).all() or slot not in SLOTS:
        raise ValueError("Invalid history")
    _,hi,lo,cl,v,b,n=hist
    if np.any(cl<=0) or np.any(v<0) or np.any(b<0) or np.any(b>v):
        raise ValueError("Invalid prices or flow")
    vectors=[]
    market=[]
    for window,scale in ((1,.005),(4,.01),(16,.02),(96,.04)):
        r=np.log(cl[:,-1]/cl[:,-1-window])/scale
        rel=r-np.median(r)
        turnover=v[:,-window:].sum(1)
        share=(2*b[:,-window:].sum(1)-turnover)/np.maximum(turnover,1.)
        trades=n[:,-window:].sum(1)
        intensity=np.log((turnover+1)/(v[:,-96:].sum(1)*window/96+1))
        value=np.log((1+turnover)/(1+trades)/100)
        high,low=hi[:,-window:].max(1),lo[:,-window:].min(1)
        position=(2*cl[:,-1]-high-low)/np.maximum(high-low,1e-10)
        breadth=(r>0).mean()-.5
        vectors.extend([rel,abs(rel),rel*rel*np.sign(rel),share*5,position,intensity,
                        value,rel*share*5,rel*intensity,rel*position,rel*r[0],
                        (high-low)/cl[:,-1]/scale])
        market.extend([r[0],np.median(r),abs(r[0]),breadth*4,np.median(share)*5,
                       np.median(intensity),np.std(np.clip(r,-4,4))])
    market.extend(int(slot==h) for h in SLOTS)
    x=np.clip(np.column_stack(vectors),-4,4)
    return x-x.mean(0),np.clip(market,-4,4),.01*np.quantile(v[:,-96:],.25,axis=1)


def labels(future):
    """Skip the waiting candle, then approximate a 3.5 hour hold with an 8% stop."""
    if future.shape!=(7,len(POOL),HORIZON+2) or not np.isfinite(future).all():
        raise ValueError("Incomplete outcome")
    op,lo=future[0,:,1:],future[2,:,1:]
    entry=op[:,0]
    stop=.92*entry
    hit=lo[:,:HORIZON]<=stop[:,None]
    first=hit.argmax(1)
    sale=np.where(hit.any(1),np.minimum(stop,op[np.arange(len(POOL)),first]),op[:,-1])
    return sale/entry-1


def observations(data):
    times,x,m,y,limits=[],[],[],[],[]
    blocked=quarantined()
    for day in range(FIRST,LAST,DAY):
        midnight=(day-ORIGIN)//STEP
        if day in blocked or not np.isfinite(data[:,:,midnight-97:midnight]).all():
            continue
        for slot in SLOTS:
            t=day+slot*STEP
            k=(t-ORIGIN)//STEP
            hist=data[:,:,k-97:k]
            a,b,c=features(hist,slot)
            times.append(t)
            x.append(a)
            m.append(b)
            limits.append(c)
            y.append(labels(data[:,:,k:k+HORIZON+2]))
    return tuple(map(np.asarray,(times,x,m,y,limits)))


def ridge(x,y,penalty):
    x=x.reshape(-1,x.shape[-1])
    y=y.ravel()
    if not len(y) or len(y)!=len(x) or penalty<=0:
        raise ValueError("Invalid training dimensions")
    mean=x.mean(0)
    center=x-mean
    w=np.linalg.solve(center.T@center+penalty*len(x)*np.eye(x.shape[-1]),center.T@(y-y.mean()))
    return np.r_[y.mean()-mean@w,w]


def fit(obs,cutoff):
    times,x,m,y,_=obs
    if cutoff%DAY:
        raise ValueError("Training must end at midnight UTC")
    use=(times>=cutoff-HISTORY*DAY)&(times<cutoff)
    if not use.any() or np.max(times[use])+(HORIZON+1)*STEP>=cutoff:
        raise ValueError("Unsettled training labels")
    clipped=np.clip(y[use],-.08,.08)
    common=clipped.mean(1)
    return ridge(x[use],clipped-common[:,None],.1),ridge(m[use],common,.5),int(use.sum())


def select_day(scores,relative,eligible,policy):
    """Take the first qualifying slot. Only the daily rule relaxes at the final decision."""
    if policy not in POLICIES:
        raise ValueError(policy)
    for s in range(len(scores)):
        if not eligible[s].any():
            continue
        values={"leader":relative[s],"laggard":-relative[s]}.get(policy,scores[s])
        j=int(np.argmax(np.where(eligible[s],values,-np.inf)))
        if (policy not in ("signal","daily") or scores[s,j]>=.004 or
                (policy=="daily" and s==len(SLOTS)-1)):
            return s,j
    return None


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    data=panel()
    obs=observations(data)
    times,x,m,y,limits=obs
    print("Validated observations",len(times),flush=True)
    log,weights=[],[]
    cost=Costs()
    for month in months("2022-07","2026-12"):
        start,end=stamp(month+"-01"),stamp(following(month)+"-01")
        cross,market,count=fit(obs,start)
        weights.append([month,count,*cross,*market])
        for day in range(start,end,DAY):
            l,r=times.searchsorted([day,day+DAY])
            if l==r:
                continue
            if r-l!=len(SLOTS):
                raise ValueError("Partial decision day")
            score=x[l:r]@cross[1:]+cross[0]+(m[l:r]@market[1:]+market[0])[:,None]
            for width in WIDTHS:
                ids=[POOL.index(a) for a in ("ETH","SOL","XRP","DOGE")] if width==4 else list(range(width))
                for policy in POLICIES:
                    choice=select_day(score[:,ids],x[l:r,ids,24],limits[l:r,ids]>=250,policy)
                    if choice is None:
                        continue
                    s,j=choice
                    j=ids[j]
                    idx=l+s
                    t=int(times[idx])
                    gain=y[idx,j]
                    log.append([width,policy,utc(t),POOL[j],score[s,j],limits[idx,j],
                                gain,(1+gain)*cost.sell/cost.buy-1])
    save_csv(OUT/"orders.csv","width policy decision_utc asset estimate reserve gross net",log)
    save_csv(OUT/"fits.csv","month slots "+" ".join(f"cross_{i}" for i in range(len(cross)))+
             " "+" ".join(f"market_{i}" for i in range(len(market))),weights)
    rows=[]
    for width in WIDTHS:
        for policy in POLICIES:
            for period in ("early","recent","full"):
                values=[v[-1] for v in log if v[:2]==[width,policy] and
                        (period=="full" or (v[2][:10]>=utc(SPLIT)[:10])==(period=="recent"))]
                if not values:
                    continue
                row=[width,policy,period,len(values),sum(v>0 for v in values),np.mean(values),
                     np.mean(sorted(values)[:-3]) if len(values)>3 else None,
                     math.prod(1+.025*v for v in values)-1]
                rows.append(row)
                if period!="full":
                    print(width,policy,period,len(values),f"{row[5]:+.3%}",f"{row[7]:+.2%}")
    save_csv(OUT/"screen.csv","width policy period trades wins mean_net mean_ex3 simulated_net",rows)


if __name__=="__main__":
    run()
