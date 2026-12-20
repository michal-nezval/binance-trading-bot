"""Refresh four independent passive bids each quarter. Stop submitting after the first filled quarter."""
import math
import numpy as np

from blind import reconcile
from daily_policy import SYMBOLS,EVENING_WEIGHT
from daily_shock import quarantined
from engine import CAPITAL
from exits import MARKETS,Exit
from market import STEP,utc,stamp
from minute_spot import START,END,MINUTE
from regime_minute import month
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from resting import Limits,execute
from resting_run import OUT
from risk_policy import after_stop
from rotation_data import panel,POOL
from spot_archive import DAY,months

DEPTHS=(.005,.01,.02,.03,.05)
TARGETS=(.006,.02)
IDS=[POOL.index(s) for s in SYMBOLS]


def windows(raw,history):
    """Skip impossible fills only. Prices and budget caps are based on the prior closed quarter."""
    if raw.shape!=(4,1440,8) or history.shape!=(6,4,192):
        raise ValueError("Unexpected minute or quarter-hour panel")
    if not np.isfinite(raw).all() or not np.isfinite(history).all():
        raise ValueError("Incomplete market day")
    previous=history[3,:,95:187]
    minimum=raw[:,:92*15,2].reshape(4,92,15)[:,:,1:].min(2)
    hits=(minimum<previous*(1-min(DEPTHS)))
    result={}
    for q,j in zip(*np.nonzero(hits.T)):
        q,j=int(q),int(j)
        prior=history[4,j,q:q+96]
        cap=min(float(.01*np.quantile(prior,.25)),float(.02*prior[-1]/15))
        if cap<10:
            continue
        last=min(95,q+16)
        op,hi,lo,cl,base,quote,_,buy=raw[j,q*15:last*15+1].T
        vwap=np.divide(quote,base,out=op.copy(),where=base>0)
        b=np.column_stack((op,hi,lo,cl,quote,vwap,base,buy))
        reconcile(b,history[:,j,96+q:96+last])
        result.setdefault(q,[]).append((j,previous[j,q],cap,b,minimum[j,q]))
    return result


def days():
    data=panel()
    blocked=quarantined()
    for name in months(START,END):
        series=[month(a,name) for a in SYMBOLS]
        for offset in range(0,len(series[0]),1440):
            d=stamp(name+"-01")+offset*MINUTE
            if d in blocked:
                continue
            k=(d-ORIGIN)//STEP
            raw=np.stack([m[offset:offset+1440] for m in series])
            yield d,windows(raw,data[:6,IDS,k-96:k+96])
        if name.endswith("-12"):
            print("Checked through",name,flush=True)


def trade(d,quotes,limits,market,cash,stops):
    for q,group in quotes.items():
        orders=[]
        for j,ref,cap,b,minimum in group:
            if minimum>=ref*(1-limits.discount)*(1-limits.penetration):
                continue
            size=EVENING_WEIGHT*(.5 if after_stop(d//DAY,stops.get(j)) else 1.)
            curve,result=execute(b,ref,cash*size,cap,Exit("resting",lead=30),limits,market)
            if result[0]>0:
                orders.append((j,curve,result))
        if orders:
            # A second fill during the same interval cannot be canceled with hindsight.
            return q,orders
    return None,[]


class Account:
    def __init__(self):
        self.cash=self.peak=CAPITAL
        self.dd=0.
        self.stops={}
        self.returns=[]
        self.trades=[]

    def apply(self,d,q,orders):
        if not orders:
            return
        t=d+q*STEP
        curve=self.cash+np.sum([c for _,c,_ in orders],axis=0)
        high=np.maximum(self.peak,np.maximum.accumulate(curve))
        self.dd=max(self.dd,float(np.max(1-curve/high)))
        self.peak=float(high[-1])
        if math.fsum(r[2] for _,_,r in orders)>self.cash*4*EVENING_WEIGHT+1e-8:
            raise ValueError("Exceeded four-order limit")
        for j,_,(qty,price,paid,received,k,i,reason,left,passive) in orders:
            if reason=="stop":
                self.stops[j]=d//DAY
            self.trades.append([utc(t),SYMBOLS[j],utc(t+k*MINUTE),utc(t+i*MINUTE),
                                paid,received,reason,left,passive/qty,received-paid])
        self.returns.append(float(curve[-1]/self.cash-1))
        self.cash=float(curve[-1])

    def stats(self,start):
        if not math.isclose(self.cash,CAPITAL+math.fsum(t[-1] for t in self.trades),abs_tol=1e-6):
            raise ValueError("Mismatched account liquidation ledger")
        values=self.returns
        return [len(self.trades),len(values),sum(v>0 for v in values),sum(v<0 for v in values),
                self.cash/CAPITAL-1,(self.cash/CAPITAL)**(365.2425*DAY/(LAST-start))-1,self.dd,
                math.prod(1+x for x in sorted(values)[:-3])-1,min(values,default=0),
                sum(r[6]=="limit" for r in self.trades),sum(r[6]=="stop" for r in self.trades),
                sum(r[7]>0 for r in self.trades)]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    accounts={(depth,target,mode,market.label):(Limits(depth,target,15,confirmation=mode=="close"),market,
              Account(),Account()) for depth in DEPTHS for target in TARGETS for mode in ("cross","close")
              for market in MARKETS[:2]}
    for day,quotes in days():
        for limits,market,full,recent in accounts.values():
            for acct in (full,recent) if day>=SPLIT else (full,):
                q,orders=trade(day,quotes,limits,market,acct.cash,acct.stops)
                acct.apply(day,q,orders)
    rows,trades=[],[]
    for key,(_,_,full,recent) in accounts.items():
        for label,account,start in (("full",full,FIRST),("recent",recent,SPLIT)):
            stats=account.stats(start)
            rows.append([*key,label,*stats])
            if key[-1]=="normal":
                print(*key,label,stats[1],stats[2],*(f"{v:+.2%}" for v in (stats[4],stats[7])),
                      stats[-1],flush=True)
        trades.extend([*key,*r] for r in full.trades)
    save_csv(OUT/"scan.csv","discount target mode market period trades active wins losses net cagr dd "
             "ex3 worst limit_sales stop_sales unfinished",rows)
    save_csv(OUT/"scan_trades.csv","discount target mode market planned_utc asset entry_utc last_sale_utc "
             "paid received reason residual passive_fraction pnl",trades)


if __name__=="__main__":
    run()
