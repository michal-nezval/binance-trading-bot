"""BTC hourly high confirmed by synchronized trade counts. Offline public data only."""
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from market import stamp,utc
from minute_spot import read,EXCLUDED,START,END,SPLIT
from report import save_csv
from spot_archive import ASSETS,DAY,months
from ws_minutes import CAPITAL,N,WEEK,calendar

OUT=Path("reports/breadth_break")
RULES=("price","trades","turnover")
FILLS=(("normal",1,.0005),("stress",1,.002),("late",3,.0005))
HOLD=210
BTC=ASSETS.index("BTC")


def detect(bars):
    """Compare a closed 5-minute bar to twelve disjoint bars strictly before it."""
    if bars.shape!=(8,N,8) or not np.isfinite(bars).all():
        raise ValueError("Invalid daily panel")
    block=bars.reshape(8,N//5,5,8)
    def previous(a):
        return sliding_window_view(a,12,axis=-1)[...,:-1,:].max(axis=-1)
    high=block[BTC,:,:,1].max(axis=1)
    close=block[BTC,:,-1,3]
    decision=np.arange(65,N+1,5)
    breakout=(close[12:]>previous(high))&(decision+HOLD+6<N)
    def breadth(field):
        activity=block[:,:,:,field].sum(axis=-1)
        above=activity[:,12:]>previous(activity)
        return above.sum(axis=0)
    count=breadth(6)
    volume=breadth(5)
    for label,valid in zip(RULES,(breakout,breakout&(count>=5),breakout&(volume>=5))):
        hits=np.flatnonzero(valid)
        if hits.size:
            i=hits[0]
            yield label,int(decision[i]),int(count[i]),int(volume[i])


def trade(btc,d,cash,delay,slip):
    entry=d+delay
    end=entry+HOLD
    if d<65 or end+delay>=N or delay<1:
        raise ValueError("Invalid UTC timing")
    cost=min(cash*.0125,btc[entry-1,5]*.01)
    if cost<11 or btc[entry,5]<=0:
        return None
    p=btc[entry,0]
    qty=cost/(1.001*(1+slip)*p)
    stops=np.flatnonzero((btc[entry:end,2]<=p*.98)&(btc[entry:end,5]>0))
    decision=int(entry+stops[0]+1) if stops.size else end
    sale=decision+delay
    while sale<N and btc[sale,5]<=0:
        sale+=1
    if sale>=N:
        raise ValueError("No verifiable exit")
    q=btc[sale,0]
    pnl=qty*q*.999*(1-slip)-cost
    share=max(qty*p/btc[entry,5],qty*q/btc[sale,5])
    return [entry,decision,sale,"stop" if stops.size else "time",p,q,cost,qty,
            share,(q-p)*qty,pnl]


def run():
    keys=[(rule,label) for rule in RULES for label,_,_ in FILLS]
    daily={k:[] for k in keys}
    trades={k:[] for k in keys}
    for m in months(START,END):
        if m in (START,SPLIT):
            cash=dict.fromkeys(keys,CAPITAL)
        panel=np.stack([read(a,m) for a in ASSETS]).reshape(8,-1,N,8)
        for day in range(panel.shape[1]):
            t=stamp(m+"-01")+day*DAY
            if t in EXCLUDED:
                continue
            bars=panel[:,day]
            signals={rule:obs for rule,*obs in detect(bars)}
            for name,delay,slip in FILLS:
                for rule in RULES:
                    k=rule,name
                    obs=signals.get(rule)
                    result=trade(bars[BTC],obs[0],cash[k],delay,slip) if obs else None
                    pnl=0.
                    if result:
                        trades[k].append([t,*obs,*result])
                        pnl=result[-1]
                        cash[k]+=pnl
                    daily[k].append([t,int(bool(obs)),int(bool(result)),int(pnl>0),pnl])
        if m.endswith("-12") or m=="2026-11":
            print(m,flush=True)
    summary=[]
    weeks=[]
    for k in keys:
        for window,left,right in (("early",START,SPLIT),("recent",SPLIT,END)):
            start,end=stamp(left+"-01"),stamp(right+"-01")
            days=[r for r in daily[k] if start<=r[0]<end]
            if len(days)!=(end-start)//DAY-sum(start<=t<end for t in EXCLUDED):
                raise ValueError("Missing daily result")
            orders=[r for r in trades[k] if start<=r[0]<end]
            w=calendar(days)
            weeks.extend([[*k,window,utc(t)[:10],*row] for t,*row in w])
            gross=sum(r[-2] for r in orders)
            net=sum(r[-1] for r in orders)
            curve=CAPITAL+np.cumsum([0]+[r[-1] for r in days])
            if abs(curve[-1]-CAPITAL-net)>1e-7:
                raise ValueError("Unreconciled cash")
            summary.append([*k,window,len(days),sum(r[1] for r in days),len(orders),
                            sum(r[-1]>0 for r in orders),len(w),sum(r[3]>0 for r in w),
                            sum(r[-1]>0 for r in w),gross,gross-net,net,
                            net-sum(sorted([r[-1] for r in orders if r[-1]>0],reverse=True)[:3]),
                            max(1-curve/np.maximum.accumulate(curve)),sum(r[-3]>.01 for r in orders)])
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"summary.csv","rule fill window days signals trades wins weeks active positive gross costs net "
             "net_without_best_three closed_drawdown over_one_percent",summary)
    save_csv(OUT/"trades.csv","rule fill day_utc signal_min trade_count_breadth turnover_breadth entry_min "
             "decision_min exit_min reason buy_open sell_open cost qty participation gross net",
             ([*k,utc(t)[:10],*r] for k in keys for t,*r in trades[k]))
    save_csv(OUT/"weeks.csv","rule fill window monday_utc signals active trades wins net",weeks)
    save_csv(OUT/"days.csv","rule fill day_utc signals trades wins net",
             ([*k,utc(t)[:10],*r] for k in keys for t,*r in daily[k]))


if __name__=="__main__":
    run()
