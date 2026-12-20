"""Second-minute primary purchases only for the part held back by visible depth."""
import math
from dataclasses import replace

import numpy as np

from book_stress import OUT,crossed,engine,profile
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate,schedule
from engine import Costs
from exits import MARKETS,simulate
from liquidity import MAX_SPREAD
from market import utc
from premium_combined import paired
from prior_size import sizing
from regime_test import FIRST,SPLIT
from report import save_csv
from rotation_data import panel
from rotation_run import load
from strength_plan import generate


def slices(bars,market,policy,depth,spread,limit,again,*,next_book=None):
    """Keep the original turnover ceiling. Each snapshot supplies at most its own depth."""
    if not (market.delay==0 and market.participation>0 and depth>=0 and 0<=spread<1 and limit>=0):
        raise ValueError("Invalid book scenario")
    b=np.array(crossed(bars,0,spread),dtype=float,copy=True)
    if spread>MAX_SPREAD:
        b[0,6]=0.
        return b,False
    available=market.participation*b[0,6]*b[0,5]
    b[0,6]=min(b[0,6],depth/b[0,5]/market.participation)
    # A stop must execute against the bid, never the retry ask. Only a
    # depth-constrained first fill leaves an observable live retry budget.
    retry=(again and limit-depth>=10 and 10<=depth<=available and
           b[0,2]>b[0,5]*(1-policy.stop))
    if retry:
        depth2,spread2=next_book if next_book is not None else (depth,spread)
        if not 0<=depth2<math.inf or not 0<=spread2<1:
            raise ValueError("Invalid next quote")
        if spread2>MAX_SPREAD or depth2<10:
            return b,False
        b[1,5]=bars[1][5]*(1+spread2*.5)
        b[1,6]=min(b[1,6],depth2/b[1,5]/market.participation)
    return b,retry


def primary(mode,params,again,events):
    def execute(groups,policy,market,*,budget,capital,record):
        (t,orders),=groups
        market=replace(market,delay=0)
        c=Costs(slip=market.slip)
        batch,allowed=[],{}
        for o,b in orders:
            med,sp,low,wide=params[o.pair[:-4]]
            depth,spread=(med,sp) if mode=="both" else (low,wide)
            limit=min(o.capacity,budget(capital,o.weight,o.capacity,c.buy)/c.buy)
            series,retry=slices(b,market,policy,depth,spread,limit,again)
            if retry:
                allowed[o.pair]=depth,limit
            # Suppress the simulator's volume-based retry on every other pair.
            cap=limit if retry else min(limit,market.participation*series[0,5]*series[0,6])
            batch.append((replace(o,capacity=cap),series))
        pieces=[]
        result=simulate([(t,batch)],replace(policy,retry=bool(allowed)),market,
                        capital=capital,record=record,partial_log=pieces)
        trades={r[0]:r for r in result[1]}
        for pair,_,at,q,net in pieces:
            depth,limit=allowed[pair]
            paid=trades[pair][5]
            if (at-t!=60000 or q<=0 or not 0<-net<=depth*c.buy+1e-7 or paid>limit*c.buy+1e-7 or
                    not math.isclose(paid+net,depth*c.buy,abs_tol=1e-7)):
                raise ValueError("Retry exceeded remaining order budget")
            events.append([pair,utc(t),limit*c.buy,paid+net,-net])
        return result
    return execute


def run():
    params=profile()
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    plan=list(schedule(base,evening,True))
    rows,trades=[],[]
    for label,left in (("full",FIRST),("recent",SPLIT)):
        for market in MARKETS[:2]:
            for mode in ("both","stress"):
                for again in (False,True):
                    parts,events=[],[]
                    result,_=evaluate(plan,trend,bars,market,left,parts=parts,
                        base_executor=primary(mode,params,again,events),
                        extra_executor=engine(mode,params,{},trend,[]),size_rule=sizing("half_evening",set()))
                    if not again:
                        baseline=parts
                    delta,ex3=paired(baseline,parts)
                    if result[9] or result[10]:
                        raise ValueError("Unsettled order")
                    key=[label,market.label,mode,int(again)]
                    rows.append([*key,*result[:6],len(events),math.fsum(r[-1] for r in events),delta,ex3])
                    trades.extend([*key,*r] for r in events)
                    print(*key,len(events),*(f"{v:+.3%}" for v in (result[4],result[5],delta,ex3)),flush=True)
    save_csv(OUT/"retry.csv","period market book retry active wins losses net cagr dd retries cost relative ex3",rows)
    save_csv(OUT/"retry_trades.csv","period market book retry pair planned_utc budget first_paid second_paid",trades)


if __name__=="__main__":
    run()
