"""Reprice scheduled buys using completed seconds and a synthetic, explicitly limited public book."""
import csv
import math
from dataclasses import replace

import numpy as np

from book_stress import OUT as SAMPLE,profile,crossed
from daily_switch import evaluate
from exits import MARKETS,simulate
from liquidity import Snapshot,DEPTH_SHARE,RULES,fill_buy
from market import STEP,utc
from prior_size import sizing
from regime_test import FIRST,SPLIT,LAST
from report import save_csv
from reversal import VOLUME_SHARE
from seconds import load,reconcile
from spot_archive import ASSETS
from weekly_execution import OUT,adapt,quote_lows
from weekly_policy import allowed
from weekly_replay import activity
from weekly_ticks import requests
from weekly_windows import inputs


def first_books(rows):
    observed={}
    for row in rows:
        t=int(row["observed_ms"])
        assets=observed.setdefault(t,set())
        if row["asset"] in assets:
            raise ValueError("Duplicate quote")
        assets.add(row["asset"])
    by_slot={}
    for t,assets in sorted(observed.items()):
        if assets!=set(ASSETS):
            raise ValueError("Incomplete observation")
        by_slot.setdefault(t//STEP,t)
    return [(t-t%STEP,t,t%STEP/1000) for t in by_slot.values() if t%STEP<=120000]


def synthetic(o,ticks,second,spread,depth):
    """Use a last trade as a proxy midpoint. Never inspect the current second."""
    if not 1<=second<120 or not 0<=spread<.01 or not 0<depth<math.inf:
        raise ValueError("Invalid book model")
    mid=ticks[second-1][3]
    if not 0<mid<math.inf:
        raise ValueError("Invalid observed price")
    bid,ask=mid*(1-spread*.5),mid*(1+spread*.5)
    volume=o.capacity*15/VOLUME_SHARE
    return Snapshot(o.pair[:-4],o.time+second*1000,1,[(bid,depth/DEPTH_SHARE/bid)],
                    [(ask,depth/DEPTH_SHARE/ask)],volume,0.,0,bid)


def execute_at(ticks,params,book,second,audit,*,second_fill=None):
    def execute(groups,policy,mode,*,budget,capital,record):
        if mode!=MARKETS[0] or book not in ("price","median","stress"):
            raise ValueError("Only ordinary paper costs are supported")
        policy,_=adapt(policy,mode,"both")
        (t,orders),=groups
        at,profile=params(t) if callable(params) else (second,params)
        k=at//60
        mode=replace(mode,delay=k)
        batch,details=[],[]
        retries={}
        for o,bars in orders:
            med,sp,low,wide=profile[o.pair[:-4]]
            depth,spread={"price":(1e9,0.),"median":(med,sp),"stress":(low,wide)}[book]
            grid=ticks[o.pair,t]
            snapshot=synthetic(o,grid,at,spread,depth)
            cap=RULES.costs.buy
            allocation=min(budget(capital,o.weight,o.capacity,cap),o.capacity*cap)
            receipt=fill_buy(snapshot,allocation)
            qty,paid=receipt if receipt else (0.,0.)
            # Entry uses fill_buy's available quantity. Do not apply a second
            # limit based on volume from the unobserved remainder of this minute.
            b=quote_lows(crossed(bars,k,spread))
            b[k,5]=snapshot.asks[0][0]
            b[k,6]=qty/mode.participation
            if second_fill and policy.name!="extra" and receipt and allocation-paid>=10.*cap:
                more=second_fill(o,grid,at,spread,depth,snapshot,allocation,receipt,b[0,2])
                if more is not None:
                    quantity,spent,ask=more
                    if k or paid+spent>allocation+1e-7 or quantity<=0 or spent<10*cap-1e-7:
                        raise ValueError("Invalid secondary budget")
                    retries[o.pair]=quantity,spent
                    b[1,5]=ask
                    b[1,6]=quantity/mode.participation
                    qty+=quantity
                    paid+=spent
            batch.append((replace(o,capacity=paid/cap,weight=paid/capital),b))
            details.append((o,qty,paid,snapshot.mid,allocation,grid[at-1][6]>0))
        pieces=[]
        result=simulate([(t,batch)],replace(policy,retry=bool(retries)),mode,capital=capital,
                        record=record,partial_log=pieces)
        pieces=[p for p in pieces if p[-1]<0]
        if len(pieces)!=len(retries):
            raise ValueError("Unmatched second fill")
        for pair,_,at,q,net in pieces:
            expected,spent=retries[pair]
            if (at!=t+60000 or not math.isclose(q,expected,abs_tol=1e-10)
                    or not math.isclose(-net,spent,abs_tol=1e-7)):
                raise ValueError("Different paper retry quantity")
        for row,trade in zip(details,result[1],strict=True):
            o,qty,paid,mid,allocation,active=row
            if (not math.isclose(trade[3],qty,abs_tol=1e-10)
                    or not math.isclose(trade[5],paid,abs_tol=1e-8)):
                raise ValueError("Executed quantity differs from paper receipt")
            audit.append([utc(t),o.pair,int(policy.name=="extra"),mid,allocation,paid,
                          int(active),trade[2],trade[7],trade[-1]])
        return result
    return execute


def verified(plan,bars):
    lookup={(o.pair,o.time):o for group in plan for _,batch,policy in group if not policy for o in batch}
    lookup.update({(o.pair,o.time):o for o in requests()})
    ticks={}
    for key,o in lookup.items():
        grid=load(o)
        reconcile(grid,bars[key])
        ticks[key]=grid
    return ticks


def run():
    with (SAMPLE/"sample.csv").open(encoding="utf-8") as file:
        slots=first_books(csv.DictReader(file))
    save_csv(OUT/"latency.csv","boundary_ms observed_ms delay_s",slots)
    times=[t for _,_,t in slots]
    trials=sorted({math.ceil(float(x)) for x in np.quantile(times,[.5,.9,1.])}|{90})
    print(len(times),"book times",trials,flush=True)
    plan,trend,bars=inputs()
    ticks=verified(plan,bars)
    print(len(ticks),"reconciled windows",flush=True)
    params=profile()
    rows,trades=[],[]
    for label,left in (("full",FIRST),("recent",SPLIT)):
        for second in trials:
            for book in ("price","median","stress"):
                audit=[]
                executor=execute_at(ticks,params,book,second,audit)
                stats,log=evaluate(plan,trend,bars,MARKETS[0],left,right=LAST,
                                   size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                                   base_executor=executor,extra_executor=executor)
                if stats[9] or stats[10] or len(log)!=len(audit):
                    raise ValueError("Incomplete book replay")
                coverage,_=activity(log,left,LAST)
                count=sum(r[5]>0 for r in audit)
                capped=sum(r[5]<r[4]-1e-7 for r in audit)
                stale=sum(not r[6] for r in audit)
                rows.append([label,second,book,*stats[:7],coverage[1],coverage[2],count,capped,stale,len(ticks)])
                trades.extend([label,second,book,*r] for r in audit)
                print(label,second,book,count,capped,stale,coverage[2],*(f"{v:+.3%}" for v in stats[4:6]),flush=True)
    save_csv(OUT/"quotes.csv","period delay_s book active wins losses net cagr dd extra_net active_weeks "
             "win_weeks buys capped no_trade_prev_second verified",rows)
    save_csv(OUT/"quote_trades.csv","period delay_s book planned_utc pair extra mid requested paid traded_prev_second "
             "last_sale_utc reason pnl",trades)


if __name__=="__main__":
    run()
