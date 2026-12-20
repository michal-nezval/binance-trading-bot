"""Research only. Screen the effects of lagged order flow on intraday rebounds."""
import argparse
from pathlib import Path
import numpy as np
from engine import CAPITAL, Costs
from market import STEP, stamp
from spot_archive import read_month, months, ASSETS, CONTROL


def load_assets(assets, start, end):
    stamp0 = stamp(start+"-01")
    size = (stamp(end+"-01")-stamp(start+"-01"))//STEP
    buf = np.full((len(assets),size,6),np.nan)
    for i,asset in enumerate(assets):
        for m in months(start,end):
            flow = {}
            rows = read_month(asset,m,flow=flow)
            for x in rows:
                buf[i,(x.t-stamp0)//STEP] = x.open,x.high,x.low,x.close,*flow[x.t]
    return buf.transpose(2,0,1)


def lag(arr, steps):
    result = np.full_like(arr,np.nan)
    result[:,steps:] = arr[:,:-steps]
    return result


def trailing(arr,n):
    if n < 1:
        raise ValueError("Invalid window")
    out = np.full(arr.shape,np.nan)
    if n <= arr.shape[1]:
        total = np.pad(np.cumsum(np.nan_to_num(arr),axis=1),((0,0),(1,0)))
        count = np.pad(np.cumsum(np.isfinite(arr),axis=1),((0,0),(1,0)))
        out[:,n-1:] = np.where(count[:,n:]-count[:,:-n]==n,
                               total[:,n:]-total[:,:-n],np.nan)
    return out


def simulate(a,mask,wait=1,hold=16,sl=.08,costs=Costs()):
    op,hi,lo,cl,v,buy=a
    enabled = mask.any(0) & (np.arange(op.shape[1])%96 + wait+1<92)
    idx = np.flatnonzero(enabled)
    if not len(idx):
        return np.zeros(op.shape[1]//96)
    idx = idx[np.r_[True, np.diff(idx//96)>0]]
    daily = np.zeros(op.shape[1]//96)
    equity = CAPITAL
    for i in idx:
        entry = i+1+wait
        end = min(entry+hold, (entry//96+1)*96-1)
        w = min(.2,.6/np.sum(mask[:,i]))
        pnl = 0.
        for j in np.flatnonzero(mask[:,i]):
            budget = min(equity*w,v[j,entry-1]/15*.02*costs.buy)
            if budget<10*costs.buy:
                continue
            px=op[j,entry]
            floor=px*(1-sl)
            hits=np.flatnonzero(lo[j,entry:end]<=floor)
            exit_px = min(floor,op[j,entry+hits[0]]) if len(hits) else op[j,end]
            pnl += budget*(exit_px*costs.sell/(px*costs.buy)-1)
        daily[i//96]=pnl/equity
        equity+=pnl
    return daily


def stats(d):
    curve = np.cumprod(np.r_[1,1+d])
    return [int(np.count_nonzero(d)),curve[-1]-1,np.max(1-curve/np.maximum.accumulate(curve)),np.prod(1+np.sort(d)[:-3])-1]


def screen(a):
    op,hi,lo,cl,v,buy=a
    share = buy/np.maximum(v,1)
    relative = v/np.maximum(1,lag(trailing(v,96),1)/96)
    strength = (cl-lo)/np.maximum(hi-lo,1e-10)
    r1 = cl/lag(cl,4)-1
    r4 = cl/lag(cl,16)-1
    print("trigger  filter        days    net    dd    ex3   double")
    for h,f in ((.04,.06),(.06,.08),(.08,.10)):
        drop = (r1<=-h) | (r4<=-f)
        for label,check in [
            ("price",True),
            ("surge",relative>=4),
            ("calm",relative<4),
            ("absorb",(share<.45)&(strength>=.5)),
            ("taker_buy",share>=.5),
            ("selling",share<.4),
            ("shift",share-lag(share,1)>.1),
            ("broad",drop.sum(0)>=2),
            ("isolated",drop.sum(0)==1),
        ]:
            mask=drop&check
            n,*result=stats(simulate(a,mask))
            stressed=stats(simulate(a,mask,costs=Costs(.002,.001)))[1]
            print(f"{h:.0%} {label:12} {n:4}",*(f"{x:7.1%}" for x in result+[stressed]))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("start")
    p.add_argument("end")
    p.add_argument("--control",action="store_true")
    args=p.parse_args()
    a=load_assets(CONTROL if args.control else ASSETS,args.start,args.end)
    screen(a)

