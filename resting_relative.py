"""Use completed peer returns to reprice passive buy orders before the next market minute."""
import argparse
import numpy as np

from blind import reconcile
from daily_policy import SYMBOLS,EVENING_WEIGHT
from daily_shock import quarantined
from exits import Exit,MARKETS
from market import STEP,stamp
from minute_spot import START,END
from regime_minute import month
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from resting import Limits,execute
from resting_run import OUT
from resting_scan import IDS,Account
from risk_policy import after_stop
from rotation_data import panel
from spot_archive import DAY,months

DEPTHS=(.005,.01,.02,.03)


def anchors(raw,relative):
    """At minute i observe only i-1 and earlier. i is for repricing, i+1 for resting."""
    i=np.arange(16,1365,2)
    if raw.shape!=(4,1440,8) or not np.isfinite(raw).all():
        raise ValueError("Incomplete market day")
    prior=raw[:,i-16,3]
    latest=raw[:,i-1,3]
    if relative:
        moves=latest/prior
        peers=np.stack([np.median(np.delete(moves,j,axis=0),axis=0) for j in range(4)])
        # Only lower the reference when other markets are falling.
        prior=prior*np.minimum(peers,1.)
    return i,prior,latest


def candidates(raw,history,relative,cache):
    i,reference,latest=anchors(raw,relative)
    low=raw[:,i+1,2]
    possible=low<np.minimum(reference*(1-min(DEPTHS)),latest*.999)
    # This prefilter skips only orders which cannot trade, never selects between competing fills.
    groups={}
    for k,j in zip(*np.nonzero(possible.T)):
        j,m=int(j),int(i[k])
        q=m//15
        if (j,q) not in cache:
            prior=history[4,j,q:q+96]
            cap=min(.01*np.quantile(prior,.25),.02*prior[-1]/15)
            last=min(95,q+16)
            op,hi,lo,cl,base,quote,_,buy=raw[j,q*15:last*15+1].T
            vwap=np.divide(quote,base,out=op.copy(),where=base>0)
            b=np.column_stack((op,hi,lo,cl,quote,vwap,base,buy))
            reconcile(b,history[:,j,96+q:96+last])
            cache[j,q]=cap,b
        cap,b=cache[j,q]
        if cap>=10:
            groups.setdefault(m,[]).append((j,reference[j,k],latest[j,k],low[j,k],cap,b))
    return groups


def fill(day,groups,depth,target,mode,market,account,hold=None):
    for m,group in groups.items():
        orders=[]
        offset=m%15
        for j,anchor,last,low,cap,bars in group:
            bid=min(anchor*(1-depth),last*.999)
            if low>=bid*.9999:
                continue
            size=EVENING_WEIGHT*(.5 if after_stop(day//DAY,account.stops.get(j)) else 1.)
            limits=Limits(depth,target,offset+2,confirmation=mode=="close",max_hold=hold)
            curve,result=execute(bars,bid/(1-depth),account.cash*size,cap,Exit("relative",lead=30),
                                 limits,market,offset=offset,include_gaps=mode=="gap")
            if result[0]>0:
                orders.append((j,curve,result))
        if orders:
            account.apply(day,m//15,orders)
            return


def run(short=False):
    OUT.mkdir(exist_ok=True,parents=True)
    excluded=quarantined()
    data=panel()
    variants=(True,) if short else (False,True)
    holds=(5,15,30,60) if short else (None,)
    accounts={(relative,depth,target,mode,market.label,hold):(market,Account(),Account())
              for relative in variants for depth in ((.01,.02) if short else DEPTHS)
              for target in ((.02,) if short else (.006,.02))
              for mode in ("cross","gap","close") for market in MARKETS[:2] for hold in holds}
    for name in months(START,END):
        series=[month(a,name) for a in SYMBOLS]
        for offset in range(0,len(series[0]),1440):
            day=stamp(name+"-01")+offset*60000
            if day in excluded:
                continue
            k=(day-ORIGIN)//STEP
            raw=np.stack([m[offset:offset+1440] for m in series])
            history=data[:6,IDS,k-96:k+96]
            cache={}
            groups={r:candidates(raw,history,r,cache) for r in variants}
            for (relative,depth,target,mode,_,hold),(market,full,recent) in accounts.items():
                for account in (full,recent) if day>=SPLIT else (full,):
                    fill(day,groups[relative],depth,target,mode,market,account,hold)
        if name.endswith("-12"):
            print("Checked through",name,flush=True)
    summary,log=[],[]
    for key,(_,full,recent) in accounts.items():
        if not short:
            key=key[:-1]
        for period,account,start in (("full",full,FIRST),("recent",recent,SPLIT)):
            stats=account.stats(start)
            summary.append([*key,period,*stats])
            if key[4]=="normal" and key[3]=="cross":
                print(*key,period,stats[1],stats[2],f"{stats[4]:+.2%}",f"{stats[7]:+.2%}",flush=True)
        log.extend([*key,*r] for r in full.trades)
    prefix="short" if short else "relative"
    fields="relative discount target mode market "+("hold " if short else "")
    save_csv(OUT/(prefix+".csv"),fields+"period trades active wins losses "
             "net cagr dd ex3 worst limit_sales stop_sales unfinished",summary)
    save_csv(OUT/(prefix+"_trades.csv"),fields+"quarter_utc asset entry_utc "
             "last_sale_utc paid received reason residual passive_fraction pnl",log)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--short",action="store_true")
    run(parser.parse_args().short)
