"""Verify midnight entries after widespread gains on the following day's minute tape."""
import argparse
import math
import numpy as np

from cross_daily import OUT,WIDTHS
from daily_policy import SYMBOLS
from daily_shock import quarantined
from daily_target import metrics
from exits import Order,Exit,MARKETS
from market import STEP,utc
from regime_test import FIRST,LAST,SPLIT,ORIGIN
from report import save_csv
from risk_replay import replay
from rotation_data import panel,POOL
from rotation_run import load
from spot_archive import DAY


def choose(closes,width):
    """Only yesterday's close, the day before, and the same close one week earlier."""
    if width not in WIDTHS or closes.shape!=(len(POOL),3):
        raise ValueError("Invalid universe")
    if not (np.isfinite(closes)&(closes>0)).all():
        return None
    latest,previous,week=closes.T
    median=float(np.median(latest/previous-1))
    if median<.02:
        return None
    ids=[POOL.index(a) for a in SYMBOLS] if width==4 else list(range(width))
    moves=latest/week-1
    j=max(ids,key=lambda i:moves[i])
    return (j,median,float(moves[j])) if moves[j]>0 else None


def plans(data):
    excluded=quarantined()
    result={w:({}, {}) for w in WIDTHS}
    selections=[]
    for day in range(FIRST,LAST,DAY):
        if day in excluded:
            continue
        k=(day-ORIGIN)//STEP
        closes=data[3][:,[k-1,k-97,k-673]]
        for width,(orders,trend) in result.items():
            pick=choose(closes,width)
            if pick is None:
                continue
            j,median,move=pick
            limit=min(.01*np.quantile(data[4,j,k-96:k],.25),.02*data[4,j,k]/15)
            t=day+STEP
            selections.append([width,utc(t),POOL[j],median,move,limit])
            if not np.isfinite(limit) or limit<10:
                continue
            orders[t]=[Order(POOL[j]+"USDT",t,float(data[0,j,k+1]),float(limit),.10)]
            trend[t]=Exit("day",hold=1440,lead=30)
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"breadth_orders.csv","width planned_utc asset median weekly capacity",selections)
    return result


def run(download):
    data=panel()
    books=plans(data)
    print("Selected",[(w,len(orders)) for w,(orders,_) in books.items()],flush=True)
    bars=load(books,data,download)
    rows,trades=[],[]
    for width,(orders,trend) in books.items():
        book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
        for market in MARKETS:
            for label,start,end in (("early",FIRST,SPLIT),("recent",SPLIT,LAST),("full",FIRST,LAST)):
                stats,days,_,log=replay(book,trend,"stopped",market,start,end)
                wins,losses,net,*_=metrics(days)
                if not math.isclose(stats[2],net,abs_tol=1e-10):
                    raise ValueError("Daily ledger error")
                rows.append([width,market.label,label,stats[0],wins,losses,net,*stats[3:7]])
                if label=="full":
                    trades.extend([width,market.label,r[0],r[1],r[2],r[5],r[7],r[8],r[9],
                                   days[r[1][:10]]] for r in log)
                print(width,market.label,label,stats[0],wins,*(f"{v:+.2%}" for v in stats[2:6]),
                      stats[6],flush=True)
    save_csv(OUT/"breadth.csv","width market period fills wins losses net cagr dd ex3 unfinished",rows)
    save_csv(OUT/"breadth_trades.csv","width market pair entry_utc last_sale_utc paid reason residual pnl net",trades)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
