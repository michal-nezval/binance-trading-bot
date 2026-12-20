"""Matched exit-policy experiments, using only previous minutes to decide."""
import argparse
import csv
import json
import math
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path

import numpy as np

from engine import CAPITAL, Costs
from flow_screen import load_assets
import market as public
from market import STEP, stamp, utc
from minute_audit import CACHE, MINUTE, timestamp
from report import atomic, save_csv
from spot_archive import ASSETS, CONTROL, HOLDOUT, DAY
from walkforward import candidates
from reversal import VOLUME_SHARE
from staging import tranche

OUT = Path("reports/exits")
SERIES = Path("data/exits")
BASKETS = {"main": ASSETS, "control": CONTROL, "new": HOLDOUT}
WARM, START, END = "2021-12", "2022-01", "2026-12"
DAYS = (stamp(END+"-01")-stamp(START+"-01"))//DAY


@dataclass(frozen=True)
class Order:
    pair: str
    time: int
    open: float
    capacity: float
    weight: float


@dataclass(frozen=True)
class Exit:
    name: str
    hold: int = 210
    stop: float = .08
    target: float = 0.
    trail: float = 0.
    stale: int = 0
    flow: bool = False
    extend: str = ""
    keep: float | None = None
    trim: str = ""
    add: str = ""
    lead: int | None = None  # None reproduces historical five-slice benchmark
    grace: int = 0  # additional sell attempts beginning at the deadline, within the same day
    entry_wait: int = 0  # research only, minutes before submitting the simulated buy
    switch_signal: int | None = None  # elapsed minutes to a newly observed primary signal
    retry: bool = False  # one more attempt on a partially filled primary order
    scale_out: str = ""  # research only, sell half at the first evening target
    profit_slices: int = 5  # research only, desired sales after the gain threshold
    close_age: int = 0  # research only, exit after a fixed number of elapsed minutes
    review_loss: bool = False  # account 22, one check after 60 minutes at the latest closed price


POLICIES = (
    Exit("time"), Exit("day",hold=1440), Exit("hour",hold=60), Exit("two_hours",hold=120),
    Exit("tight",stop=.04), Exit("target",target=.04),
    Exit("trail",trail=.025), Exit("stale",stale=60), Exit("flow",flow=True),
    Exit("winners",hold=1440,extend="positive"),
    Exit("losers",hold=1440,extend="negative"),
)


@dataclass(frozen=True)
class Market:
    label: str
    participation: float = .02
    slip: float = .0005
    delay: int = 1


MARKETS = (Market("normal"),Market("thin",.005,.002),Market("late",delay=3))


def select(a,assets,origin=stamp(WARM+"-01"),first_day=stamp(START+"-01"),*,wait=1):
    if wait not in (0,1):
        raise ValueError("Invalid reversal timing")
    start=(first_day-origin)//STEP
    events=candidates(a)
    eligible=events.peer & (events.time>=start)
    times,ids=events.time[eligible],events.asset[eligible]
    _,first=np.unique(times//96,return_index=True)
    for k in first:
        t=int(times[k])
        entry=t+1+wait
        group=ids[k:times.searchsorted(t,side="right")]
        for j in group:
            cap=min(.02*a[4,j,entry-1]/15,.01*np.quantile(a[4,j,t-96:t],.25))
            if cap>=10:
                yield Order(assets[j]+"USDT",origin+entry*STEP,float(a[0,j,entry]),
                            float(cap),min(.20,.60/len(group)))


def decode(order,raw):
    last=order.time//DAY*DAY+DAY-STEP
    if len(raw)!=(last-order.time)//MINUTE+1:
        raise ValueError(f"Missing minutes {order.pair} {utc(order.time)}")
    data=[]
    for i,row in enumerate(raw):
        t=order.time+i*MINUTE
        if int(row[0])!=t or int(row[6])!=t+MINUTE-1:
            raise ValueError("Unexpected candle time")
        op,hi,lo,cl,base=map(float,row[1:6])
        quote,buy=float(row[7]),float(row[10])
        if not (0<lo<=min(op,cl)<=max(op,cl)<=hi<math.inf and
                0<=buy<=quote<math.inf and 0<=base<math.inf and bool(base)==bool(quote)):
            raise ValueError("Invalid price or turnover")
        vwap=quote/base if base else op
        if not lo*.9999<=vwap<=hi*1.0001:
            raise ValueError("VWAP outside candle")
        data.append((op,hi,lo,cl,quote,vwap,base,buy))
    if not math.isclose(order.open,data[0][0],rel_tol=1e-8):
        raise ValueError("Entry mismatch")
    return data


def bars_for(order,online=False):
    if order.pair not in {a+"USDT" for assets in BASKETS.values() for a in assets}:
        raise ValueError(order.pair)
    name=f"{order.pair}-{order.time}.json"
    path=SERIES/name
    if path.exists():
        return decode(order,json.loads(path.read_text(encoding="utf-8")))
    short=CACHE/name
    rows=json.loads(short.read_text(encoding="utf-8")) if short.exists() else []
    last=order.time//DAY*DAY+DAY-STEP
    while online and order.time+len(rows)*MINUTE<=last:
        start=order.time+len(rows)*MINUTE
        page=public.get("klines",symbol=order.pair,interval="1m",startTime=start,
                        endTime=last+MINUTE-1,limit=min(1000,(last-start)//MINUTE+1))
        if not page or int(page[0][0])!=start:
            raise ValueError(f"Gap at {order.pair} {utc(start)}")
        rows.extend(page)
    data=decode(order,rows)
    if online:
        atomic(path,json.dumps(rows))
    return data


def prepare(orders,online=False):
    if online:
        SERIES.mkdir(exist_ok=True,parents=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for i,_ in enumerate(pool.map(lambda o:bars_for(o,True),orders),1):
                if i%50==0:
                    print(i,len(orders),flush=True)
    groups=[]
    for time,batch in groupby(orders,key=lambda o:o.time):
        groups.append((time,[(o,bars_for(o)) for o in batch]))
    return groups


def trigger(policy,price,peak,bars,i,age):
    """The latest completed minute is i-1. Never sell on that same minute."""
    op,hi,lo,close=bars[i-1][:4]
    if lo<=price*(1-policy.stop):
        return "stop"
    if policy.target and close>=price*(1+policy.target):
        return "target"
    if policy.close_age and age>=policy.close_age:
        return "age"
    if policy.trail and peak>=price*1.03 and close<=peak*(1-policy.trail):
        return "trail"
    if policy.keep is not None and peak>=price*(1+policy.stop) and close<=price+policy.keep*(peak-price):
        return "giveback"
    if policy.stale and age>=policy.stale and close<price:
        return "stale"
    if policy.flow and age>=5 and close>=price*1.02:
        prev=bars[i-5:i]
        total=math.fsum(b[4] for b in prev)
        if total and math.fsum(b[7] for b in prev)<.4*total:
            return "flow"
    return None


def partial_signal(rule,price,close,age,quote,base,recent,takers):
    """Evaluate only after closing a complete quarter-hour following the order."""
    if rule=="fixed":
        return age>=240
    if rule=="profit":
        return close>=price*1.08
    if rule=="weak":
        return age>=60 and close<price and close*base<quote
    if rule=="dip":
        return age>=60 and close<=price*.98 and close*base<quote
    if rule=="selling":
        return age>=60 and close*base<quote and takers<.40*recent
    if rule=="fade":
        return close>=price*1.04 and takers<.40*recent
    raise ValueError("Invalid trim rule")


def partial_target(mode,bars,i,k):
    if mode in ("hold","giveback"):
        return True
    # Five complete post-entry minutes. Exclude the entry and current sale minutes.
    if i-k<6:
        return False
    block=bars[i-5:i]
    volume=math.fsum(b[4] for b in block)
    if volume<=0 or block[-1][3]<=block[0][0]:
        return False
    share=math.fsum(b[7] for b in block)/volume
    if mode=="buyers":
        return share>.55
    if mode=="absorption":
        return share<.45
    raise ValueError("Invalid partial target mode")


def fill(bars,allocation,capacity,policy,market,*,partial_log=None,reserve=0.,resting_buy=None,
         resting_sell=None):
    if policy.profit_slices!=5 or policy.close_age:
        if (policy.name!="extra" or policy.lead!=30 or not 0<policy.target<1
                or type(policy.profit_slices) is not int or policy.profit_slices not in (1,2,5)
                or type(policy.close_age) is not int or not 0<=policy.close_age<=180):
            raise ValueError("Invalid evening exit timing")
    if policy.scale_out and (policy.scale_out not in ("hold","giveback","buyers","absorption")
            or not 0<policy.target<1 or reserve or policy!=Exit(policy.name,lead=30,
            target=policy.target,stop=policy.stop,switch_signal=policy.switch_signal,scale_out=policy.scale_out)):
        raise ValueError("Partial target requires a staged evening exit without other adjustments")
    if policy.retry and (market.delay or policy.entry_wait or policy.lead!=30 or reserve or
                         not 0<policy.stop<1 or
                         policy!=Exit(policy.name,hold=policy.hold,lead=30,retry=True,stop=policy.stop)):
        raise ValueError("Retry requires a first-minute primary order with standard exits")
    if policy.grace and (policy.lead is None or not 1<=policy.grace<=15):
        raise ValueError("Grace period requires staged sales and at most 15 minutes")
    if policy.lead is not None and (not 0<=policy.lead<=30 or policy.hold not in (210,690,1440)
                                    or policy.extend or policy.trim or policy.add):
        raise ValueError("Staging requires a four-hour, twelve-hour or end-of-day position")
    if policy.trim and policy.add:
        raise ValueError("Only one intraday adjustment is supported")
    c=Costs(slip=market.slip)
    if not isinstance(policy.entry_wait,int) or policy.entry_wait<0:
        raise ValueError("Invalid wait before buying")
    k=market.delay+policy.entry_wait
    end=min(len(bars)-1, max(240,policy.hold+30))
    marks=np.zeros(len(bars))
    if k+5>=end-30:
        raise ValueError("Not enough time to unwind")
    price,cost,available=bars[k][5],c.buy,market.participation*bars[k][6]
    if resting_sell is not None and (not callable(resting_sell) or not 0<policy.target<1
            or reserve or policy!=Exit("extra",hold=1440,lead=30,target=policy.target,
                                       entry_wait=policy.entry_wait,switch_signal=policy.switch_signal)):
        raise ValueError("Resting sale requires a plain full-session supplemental trade")
    if resting_buy is not None:
        # A verified passive purchase keeps the normal spread/slip model on sales.
        bid,opposite=resting_buy
        if (policy!=Exit("extra",hold=policy.hold,lead=30,target=policy.target,entry_wait=policy.entry_wait,
                         switch_signal=policy.switch_signal) or reserve or
                not 0<bid<math.inf or bars[k][2]>=bid or not 0<opposite<math.inf):
            raise ValueError("Invalid resting purchase")
        price,cost,available=bid,1+c.fee,min(available,opposite)
    qty=min(allocation/(price*cost),capacity/price,available)
    if qty*price<10:
        return marks,(0.,0.,0.,0.,k,"skip",0.)
    paid=qty*price*cost
    inventory=qty
    proceeds=0.
    exit_next=False
    peak=price
    marks[k]=qty*bars[k][3]*c.sell-paid
    reason=None
    started=None
    trim_start=None
    pending=0.
    steps=0
    closed_volume=0.
    turnover=base=0.
    for i in range(k+1,min(len(bars),end+policy.grace)):
        if i==210 and policy.extend and end>240 and reason is None:
            positive=inventory*bars[i-1][3]*c.sell>=paid
            if positive!=(policy.extend=="positive"):
                end=240
        if i>=end+policy.grace:
            break
        peak=max(peak,bars[i-1][3])
        decision=trigger(policy,price,peak,bars,i,i-k)
        if resting_sell is not None and decision=="target":
            decision=None
        if policy.scale_out and reason is None and decision!="stop":
            if trim_start is not None:
                # The first target cannot sell another half. Close the remainder
                # after giving back half the peak gain on a completed minute.
                decision=("giveback" if policy.scale_out!="hold" and
                          bars[i-1][3]<=price+.5*(peak-price) else None)
            elif decision=="target" and i<end-30 and partial_target(policy.scale_out,bars,i,k):
                trim_start=i
                pending=inventory*.5
                decision=None
        if policy.retry and i==1 and decision is None and i<end-30:
            # One retry, using only the unused original notional. Keep the higher
            # stop if the second buy is cheaper. No retry after a failed first fill.
            vwap,volume=bars[i][5:7]
            remaining=min(allocation/c.buy,capacity)-paid/c.buy
            extra=min(remaining/vwap,market.participation*volume)
            if extra*vwap>=10:
                spent=extra*vwap*c.buy
                qty+=extra
                inventory+=extra
                paid+=spent
                price=max(price,paid/(qty*c.buy))
                if partial_log is not None:
                    partial_log.append((i,extra,-spent))
        if decision=="stop":
            reason="stop"
        if exit_next and reason is None:
            reason="switch" if policy.switch_signal is not None and i>=policy.switch_signal+market.delay else "hour"
        if reason is None:
            reason=decision
            if (reason is None and policy.switch_signal is not None
                    and i>=policy.switch_signal+market.delay):
                reason="switch"
            if reason is None and policy.lead is None and (i>=end-30 or i-k>=policy.hold):
                reason="time"
        if policy.review_loss and reason is None and i-k==60:
            # First price known at the hour. The next fresh minute is the earliest sale.
            exit_next=inventory*bars[i-1][3]*c.sell<paid
        requested=None
        if policy.lead is not None and reason in (None,"time") and i>=end-30:
            # Entries and deadlines are UTC quarter hours. Use the last closed
            # quarter and previous minute close, never the current fill volume.
            if i%15==0:
                closed_volume=math.fsum(b[4] for b in bars[i-15:i])
            limit=VOLUME_SHARE*closed_volume/15/bars[i-1][3]
            requested,steps=tranche(inventory,limit,(end-i)*MINUTE,steps,policy.lead)
            if steps:
                reason="time"
        if (policy.trim or reserve>0.) and reason is None and trim_start is None and i%15==0:
            # The first block includes the minute(s) before execution. These are
            # public observations from the scheduled order onward.
            block=bars[i-15:i]
            recent=math.fsum(b[4] for b in block)
            takers=math.fsum(b[7] for b in block)
            turnover+=recent
            base+=math.fsum(b[6] for b in block)
            if partial_signal(policy.trim or policy.add,price,bars[i-1][3],i,turnover,base,recent,takers):
                trim_start=i
                if policy.trim:
                    pending=inventory*.5
                elif i<end-60:
                    # Keep the original stop and deadline. Never spend early sale
                    # proceeds or transfer another position's reserved cash.
                    vwap,volume=bars[i][5:7]
                    amount=min(reserve/c.buy,.5*paid/c.buy,capacity-paid/c.buy,
                               .02*recent/15,market.participation*volume*vwap)
                    if amount>=10:
                        added=amount/vwap
                        inventory+=added
                        qty+=added
                        paid+=amount*c.buy
                        if partial_log is not None:
                            partial_log.append((i,added,-amount*c.buy))
        if reason:
            if started is None:
                started=i
            op,_,_,_,_,vwap,volume,_=bars[i]
            slices=policy.profit_slices if reason=="target" else 5
            desired=inventory if reason=="stop" else inventory/max(1,slices-(i-started))
            if requested is not None:
                desired=requested
            sold=min(desired,market.participation*volume)
            px=min(op,price*(1-policy.stop),vwap) if reason=="stop" else vwap
            proceeds+=sold*px*c.sell
            inventory-=sold
        elif resting_sell is not None and i>=k+2 and i<end-30:
            # Post only after the entry minute and one submission minute.
            # A stop and target touched in the same candle cannot prove a sale.
            target=price*(1+policy.target)
            if bars[i][2]>price*(1-policy.stop):
                eligible=resting_sell(i,target)
                if not 0<=eligible<math.inf:
                    raise ValueError("Invalid resting sale capacity")
                sold=min(inventory,eligible,market.participation*bars[i][6])
                if sold>0:
                    amount=sold*target*(1-c.fee)
                    proceeds+=amount
                    inventory-=sold
                    if partial_log is not None:
                        partial_log.append((i,sold,amount))
                    if inventory<1e-12:
                        reason="limit"
        elif pending>1e-12:
            vwap,volume=bars[i][5:7]
            sold=min(pending/max(1,5-(i-trim_start)),market.participation*volume)
            if sold>0:
                pending-=sold
                inventory-=sold
                proceeds+=sold*vwap*c.sell
                if partial_log is not None:
                    partial_log.append((i,sold,sold*vwap*c.sell))
        marks[i]=proceeds+inventory*bars[i][3]*c.sell-paid
        if inventory<1e-12:
            marks[i:]=proceeds-paid
            inventory=0.
            break
    cutoff=min(len(bars)-1,end+policy.grace)
    marks[cutoff:]=proceeds-paid
    average=paid/c.buy/qty if policy.add or policy.retry else price
    return marks,(qty,paid,average,proceeds,min(i,end+policy.grace-1),reason,inventory)


def simulate(groups,policy,market,*,fixed=False,overrides=None,record=None,budget=None,stagger=False,
             on_close=None,partial_log=None,capital=CAPITAL):
    if not 0<capital<math.inf:
        raise ValueError("Invalid starting capital")
    cash=peak=float(capital)
    dd=0.
    trades=[]
    results={}
    for time,batch in groups:
        day=utc(time)[:10]
        if day in results:
            raise ValueError("Multiple batches per day")
        curve=np.full(len(batch[0][1]),cash)
        current=overrides.get(time,policy) if overrides else policy
        spent=0.
        for o,bars in batch:
            available=capital if fixed else cash
            allocation=available*o.weight
            if budget is not None:
                allocation=budget(available,o.weight,o.capacity,Costs(slip=market.slip).buy)
                if not 0<=allocation<=available*o.weight:
                    raise ValueError("Budget exceeds allocation")
            reserve=0.
            if current.add:
                w=min(.35,.60/len(batch),1.5*o.weight)
                total=budget(available,w,o.capacity,Costs(slip=market.slip).buy) if budget else available*w
                reserve=max(0.,min(total,available*w)-allocation)
                if current.add=="immediate":
                    allocation+=reserve
                    reserve=0.
            pieces=[] if partial_log is not None else None
            marks,details=fill(bars,allocation,o.capacity,current,market,partial_log=pieces,reserve=reserve)
            if pieces:
                partial_log.extend((o.pair,o.time,o.time+i*MINUTE,q,net) for i,q,net in pieces)
            qty,basis,buy,proceeds,i,reason,left=details
            offset=0
            if stagger:
                delta=o.time-time
                offset=delta//MINUTE
                if delta<0 or delta%MINUTE or len(marks)+offset!=len(curve):
                    raise ValueError("Invalid intraday entry alignment")
            curve[offset:]+=marks
            spent+=basis
            trades.append([o.pair,utc(time+(market.delay+current.entry_wait+offset)*MINUTE),utc(time+(i+offset)*MINUTE),
                           qty,buy,basis,proceeds,reason,left,marks[-1]])
        if spent>cash+1e-8:
            raise ValueError("Insufficient funds")
        high=np.maximum(peak,np.maximum.accumulate(curve))
        dd=max(dd,float(np.max(1-curve/high)))
        peak=float(high[-1])
        results[day]=float(curve[-1]/cash-1)
        cash=float(curve[-1])
        if record is not None:
            record(time,curve)
        if on_close is not None:
            on_close(time,results[day],trades[-len(batch):])
    if not math.isclose(capital+math.fsum(t[-1] for t in trades),cash,abs_tol=1e-6):
        raise ValueError("Inconsistent ledger")
    ex3=math.prod(1+x for x in sorted(results.values())[:-3])-1
    row=[market.label,policy.name,sum(r[3]>0 for r in trades),sum(x!=0 for x in results.values()),
         cash/capital-1,(cash/capital)**(365.2425/DAYS)-1,dd,ex3,sum(t[-2]>0 for t in trades)]
    return row,trades,results


def panel(name,orders,online=False):
    folder=OUT/name
    folder.mkdir(exist_ok=True,parents=True)
    save_csv(folder/"orders.csv","pair planned_utc open capacity weight",
             ([o.pair,utc(o.time),o.open,o.capacity,o.weight] for o in orders))
    groups=prepare(orders,online)
    summary=[]
    matched=[]
    for market in MARKETS:
        for policy in POLICIES:
            row,trades,results=simulate(groups,policy,market)
            _,fixed,_=simulate(groups,policy,market,fixed=True)
            if policy==POLICIES[0]:
                baseline=fixed
            added={}
            for ref,new in zip(baseline,fixed,strict=True):
                if ref[:2]!=new[:2] or ref[3:6]!=new[3:6]:
                    raise ValueError("Entry mismatch")
                date=new[1][:10]
                added[date]=added.get(date,0.)+new[-1]-ref[-1]
            row.extend([math.fsum(added.values()),sum(v>1e-8 for v in added.values()),
                        sum(v< -1e-8 for v in added.values())])
            summary.append(row)
            matched.extend([[market.label,policy.name,day,results[day],added[day]] for day in added])
            if market.label=="normal":
                save_csv(folder/(policy.name+".csv"),
                         "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",trades)
            print(name,market.label,policy.name,*(f"{x:.2%}" for x in row[4:8]),
                  row[8],round(row[9],1),*row[10:],flush=True)
    save_csv(folder/"summary.csv",
             "market exit trades days net cagr minute_dd ex3 unfinished matched_usdt better_days worse_days",summary)
    save_csv(folder/"matched.csv","market exit day_utc return matched_usdt",matched)


def run(name,online,reuse=False):
    if reuse:
        with (OUT/name/"orders.csv").open(encoding="utf-8") as file:
            orders=[Order(r["pair"],timestamp(r["planned_utc"]),float(r["open"]),
                          float(r["capacity"]),float(r["weight"])) for r in csv.DictReader(file)]
    else:
        assets=BASKETS[name]
        data=load_assets(assets,WARM,END)
        orders=list(select(data,assets))
    if name!="new":
        with (OUT.parent/"walkforward"/name/"reserve.csv").open(encoding="utf-8") as f:
            expected=[(r["pair"],timestamp(r["entry_utc"])) for r in csv.DictReader(f)]
        # The older ledger orders same-time entries by their eventual exit.
        if sorted(expected)!=sorted((o.pair,o.time) for o in orders):
            raise ValueError("Does not reproduce the original entry set")
    panel(name,orders,online)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("basket",choices=BASKETS)
    p.add_argument("--download",action="store_true")
    p.add_argument("--reuse",action="store_true",help="Use existing entry ledger")
    args=p.parse_args()
    run(args.basket,args.download,args.reuse)
