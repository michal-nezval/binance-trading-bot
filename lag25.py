"""BTC one-minute impulses. Matched long-only paper accounts, no order book inference."""
from pathlib import Path
import math
import numpy as np

from market import stamp,utc
from micro_integrity import compare
from minute_spot import START,END,EXCLUDED,read
from regime25_archive import lower_priority
from report import save_csv
from spot_archive import DAY,ASSETS,months
from ws_minutes import Rule,simulate,CAPITAL

OUT=Path("reports/flow25/lead")
RULES=(Rule("normal"),Rule("late",delay=3),Rule("stress",slip=.002))
ROLES=("slow","fast","btc")
HORIZONS=(1,5,30,60)


def detect(bars):
    """d = UTC minute immediately after the close. Also works on a prefix of a day."""
    d=np.arange(30,min(bars.shape[1],1350)+1)
    r=bars[0,d-1,3]/bars[0,d-2,3]-1
    vol,buy=bars[0,d-1,5],bars[0,d-1,7]
    strong=np.where(r>0,buy,vol-buy)>=.55*vol
    ready=30
    count=0
    for k in np.flatnonzero(strong & (np.abs(r)>=.002)):
        t=int(d[k])
        if t<ready or not (bars[:,t-2:t,5]>0).all():
            continue
        sign=1 if r[k]>0 else -1
        moves=bars[1:,t-1,3]/bars[1:,t-2,3]-1
        same=moves*sign
        lag=np.flatnonzero((same>=0)&(same<=abs(r[k])-.001))
        fast=int(np.argmax(same))
        if not len(lag) or same[fast]<abs(r[k]):
            continue
        slow=int(lag[np.argmin(same[lag])])
        yield t,"up" if sign>0 else "down",(slow+1,fast+1,0),r[k],buy[k]/vol[k]
        ready=t+100
        count+=1
        if count==3:
            break


def response(book,d):
    """Prices relative to entry open, except signal and untradeable wait."""
    entry=d+1
    times=[entry]+[entry+h for h in HORIZONS]
    if not (book[times,5]>0).all():
        return None
    op=book[times,0]
    return [book[d-1,3]/book[d-2,3]-1,op[0]/book[d-1,3]-1,*(op[1:]/op[0]-1)]


def sessions(issues):
    for month in months(START,END):
        grids=[]
        bad=set(EXCLUDED)
        for a in ASSETS:
            raw=read(a,month)
            n,rows=compare(a,month,minutes=raw)
            if n!=int(np.isfinite(raw[::15,0]).sum()):
                raise ValueError(f"Quarter count: {a} {month}")
            bad.update(stamp(row[1][:10]) for row in rows)
            issues.extend(rows)
            grids.append(raw.reshape(-1,1440,8))
        for j,bars in enumerate(np.stack(grids,axis=1)):
            day=stamp(month+"-01")+j*DAY
            yield utc(day)[:10],None if day in bad else bars
        if month.endswith(("01","07","11")):
            print(month,len(issues),flush=True)


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    issues,days,events,orders=[],[],[],[]
    balances={}
    for date,bars in sessions(issues):
        if bars is None:
            days.append([date,0,0])
            continue
        signals=list(detect(bars))
        days.append([date,1,len(signals)])
        for d,side,assets,btc,share in signals:
            metrics=[response(bars[a],d) for a in assets]
            complete=None not in metrics
            for role,a,values in zip(ROLES,assets,metrics):
                events.append([date,d,side,btc,share,role,ASSETS[a],int(complete),
                               *(values if complete else [None]*6)])
        # All variants see the original signals, even with missing future prices.
        for side in ("up","down"):
            for idx,role in enumerate(ROLES):
                candidates=[(d-1,assets[idx]) for d,s,assets,_,_ in signals if s==side]
                if not candidates:
                    continue
                for rule in RULES:
                    key=side,role,rule.name
                    cash=balances.get(key,CAPITAL)
                    trades,cash,until=simulate(bars,candidates,rule,cash,0)
                    if until>1470:
                        raise ValueError("Cooldown crosses first decision")
                    balances[key]=cash
                    orders.extend([[date,*key,*row] for row in trades])
    for key,cash in balances.items():
        pnl=math.fsum(r[-2] for r in orders if tuple(r[1:4])==key)
        if not math.isclose(cash-CAPITAL,pnl,abs_tol=1e-7):
            raise ValueError(key)
        print(key,round(pnl,2))
    save_csv(OUT/"differences.csv","asset time_utc field minute_sum quarter relative_difference",issues)
    save_csv(OUT/"days.csv","date used signals",days)
    save_csv(OUT/"responses.csv","date d side btc buy_share role asset complete move wait m1 m5 m30 m60",events)
    save_csv(OUT/"orders.csv","date side role mode asset d entry decision exit reason cost proceeds gross pnl participation",orders)


if __name__=="__main__":
    lower_priority()
    run()
