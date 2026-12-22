"""Five-minute Binance Spot USDC inputs. No targets, future fills or L2 quality flags."""
import numpy as np

from market92 import ASSETS, COLUMNS, MINUTE, check
from periodic27_data import NAMES, aggregate, indicators, ratio
from regime26 import DAY, context


MINUTES=1440
STEP=5
WINDOWS=(1,5,15,60)
TREND=("btc_vs_ma200","btc_ma50_vs_ma200","btc_vol30d","btc_bull","btc_bear")
FLOW=("move","range","vs_vwap","quote","pressure","count_pressure",
      "concentration","largest_buy","largest_sell","active_fraction","relative_move")
TAIL=("buy_5s","sell_5s","buy_30s","sell_30s","last_age_s","pulse","relative_pressure")
FIELDS=NAMES+TREND+tuple(f"{k}_{w}m" for w in WINDOWS for k in FLOW)+TAIL


def background(midnight,closes):
    """Keep the halving age for diagnostics only. Require 200 consecutive BTC closes."""
    check(midnight%DAY==0 and all(midnight-i*DAY in closes for i in range(1,201)),
          "Incomplete BTC daily history")
    phase,slow,spread,vol,age=context(midnight,closes)
    check(vol is not None and np.isfinite([slow,spread,vol]).all(),"Invalid daily context")
    return np.array([slow,spread,vol,phase=="bull",phase=="bear"]),age


def short_flow(x,ends,cuts):
    # Each row at t uses [t-w,t), including for the peer comparisons.
    out=[]
    for w in WINDOWS:
        rows=x[ends[:,None]-np.arange(w,0,-1)]
        close=rows[:,-1,:,3]
        move=np.log(close/rows[:,0,:,0])
        span=np.log(rows[:,:,:,1].max(1)/rows[:,:,:,2].min(1))
        base,q,n,b,nb=rows[:,:,:,4:9].sum(1).transpose(2,0,1)
        delta=ratio(close*base-q,q)
        pressure=ratio(2*b-q,q)
        out.extend([move,span,delta,np.log1p(q),pressure,ratio(2*nb-n,n),
                    ratio(rows[:,:,:,12].sum(1),q*q),ratio(rows[:,:,:,10].max(1),q),
                    ratio(rows[:,:,:,11].max(1),q),(rows[:,:,:,6]>0).mean(1),
                    move-np.median(move,axis=1,keepdims=True)])
        if w==5:
            recent=pressure
            recent_quote=q
    last=x[ends-1]
    minute_q=last[:,:,5]
    out.extend(ratio(last[:,:,col],minute_q) for col in (15,16,13,14))
    # Age is relative to each cutoff, never relative to the end of the batch.
    times=x[ends[:,None]-np.arange(60,0,-1),:,17].max(1)
    age=np.where(times>0,(cuts[:,None]*1000-times)/1_000_000,3600.)
    out.extend([age,ratio(5*minute_q,recent_quote),
                recent-np.median(recent,axis=1,keepdims=True)])
    return out


def features(values,start_ms,cutoffs,btc_closes):
    """Input shape [minutes,assets,18]. Cutoffs are contiguous 5m UTC times within one day.

    Identical code for a single point with 24h of trailing data and a full day.
    Timestamps in the trade column are exchange microseconds, not receive times.
    """
    cuts=np.asarray(cutoffs)
    check(cuts.ndim==1 and len(cuts)>0 and cuts.dtype==np.int64 and
          start_ms%60000==0 and cuts[0]%300000==0 and np.all(np.diff(cuts)==300000) and
          cuts[-1]//DAY==cuts[0]//DAY,"Invalid decision clock")
    ends=(cuts-start_ms)//60000
    check(values.ndim==3 and values.shape[1:]==(len(ASSETS),len(COLUMNS)) and
          ends[0]>=MINUTES and ends[-1]<=len(values),"Invalid observation grid")
    left=int(ends[0])-MINUTES
    x=values[left:int(ends[-1])]
    ends=ends-left
    check(np.isfinite(x).all(),"Non-finite history")
    times=x[:,:,17]
    begin=(start_ms+left*60000)*1000+np.arange(len(x),dtype=np.int64)[:,None]*MINUTE
    check(np.where(x[:,:,6]>0,(times>=begin)&(times<begin+MINUTE),times==0).all(),
          "Print outside observation minute")
    midnight=int(cuts[0]//DAY*DAY)
    regime,_=background(midnight,btc_closes)
    classic=np.empty((len(cuts),len(ASSETS),len(NAMES)),dtype=np.float32)
    # Three staggered 15m grids all finish at each decision's latest closed minute.
    for k in range(min(3,len(ends))):
        stops=ends[k::3]
        raw=x[stops[0]-MINUTES:stops[-1],:,:8]
        closed,_=aggregate(raw.transpose(1,0,2))
        classic[k::3]=indicators(closed)
    flow=short_flow(x,ends,cuts)
    daily=np.broadcast_to(regime,(*classic.shape[:2],len(TREND)))
    result=np.concatenate((classic,daily,np.stack(flow,axis=-1)),axis=-1).astype(np.float32)
    check(result.shape==(*classic.shape[:2],len(FIELDS)) and np.isfinite(result).all(),
          "Invalid predictor matrix")
    return result
