"""Fixed December extension for the published daily rules, isolated from paper account state."""
import argparse
import json
import math
from pathlib import Path
import numpy as np

import market
from benchmark import BOUNDARY,current
from blind import reconcile
from btc_strength import strength
from daily_frequency import pick
from daily_policy import SYMBOLS,EVENING_WEIGHT,TAKE
from daily_target import metrics,attribution
from engine import CAPITAL,Costs
from exits import Exit,MARKETS,Order,decode
from market import STEP,stamp,utc
from report import atomic,save_csv
from risk_replay import replay
from rotation_data import panel,POOL
from spot_archive import DAY,ASSETS
from walkforward import candidates

ROOT=Path("data/december_check")
OUT=Path("reports/daily/december")
END=stamp("2026-12-19")
WARM=BOUNDARY-DAY


def fetch(path,pair,interval,start,end,count,download):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    if not download:
        raise FileNotFoundError(path)
    if pair not in {a+"USDT" for a in ASSETS} or not WARM<=start<end<=END or not 1<=count<=1000:
        raise ValueError("Invalid archive parameters")
    rows=market.get("klines",symbol=pair,interval=interval,startTime=start,endTime=end-1,limit=count)
    if len(rows)!=count or rows[0][0]!=start or rows[-1][6]!=end-1:
        raise ValueError("Incomplete public history")
    atomic(path,json.dumps(rows))
    return rows


def prices(download):
    root=ROOT/"quarters.json"
    if root.exists():
        a=np.array(json.loads(root.read_text(encoding="utf-8")),dtype=float)
    else:
        cutoff,cached,_=current()
        a=cached[:,:,:int((END-WARM)//STEP)]
        if cutoff<END:
            missing=(END-cutoff)//STEP
            tail=np.empty((6,len(ASSETS),missing))
            for j,asset in enumerate(ASSETS):
                rows=fetch(ROOT/f"{asset}-{cutoff}.json",asset+"USDT","15m",cutoff,END,missing,download)
                for i,(b,r) in enumerate(zip(market.parse(rows,cutoff),rows,strict=True)):
                    tail[:,j,i]=b.open,b.high,b.low,b.close,float(r[7]),float(r[10])
            a=np.concatenate((a,tail),axis=2)
    if a.shape!=(6,len(ASSETS),(END-WARM)//STEP) or not np.isfinite(a).all():
        raise ValueError("Incomplete December candles")
    if np.any((a[5]<0)|(a[4]<a[5])|(a[2]<=0)|(a[1]<a[2])):
        raise ValueError("Invalid market data")
    old=panel()
    if not np.allclose(old[:6,[POOL.index(s) for s in ASSETS],-96:],a[:,:,:96],rtol=1e-8,atol=1e-6):
        raise ValueError("November and December do not join")
    # This slice may be evaluated with the evening-only path only while both full rules agree.
    history=np.concatenate((old[:6,[POOL.index(s) for s in ASSETS],-31*96:],a[:,:,96:]),axis=2)
    e=candidates(history)
    if np.any(e.peer&(e.time>=31*96)):
        raise ValueError("A reversal requires a full primary replay")
    for k in range(31*96,history.shape[2],96):
        if strength(history[3,0,k-1-30*96:k:96]).allow("both"):
            raise ValueError("An active BTC regime requires primary replay")
    if not root.exists():
        atomic(root,json.dumps(a.tolist(),allow_nan=False))
    return a


def book(data,download):
    subset=data[:,[ASSETS.index(a) for a in SYMBOLS]]
    orders=[]
    for day in range(BOUNDARY,END,DAY):
        k,j=pick(subset,(day-WARM)//STEP,"laggard")
        symbol=SYMBOLS[j]+"USDT"
        cap=min(.01*np.quantile(subset[4,j,k-96:k],.25),.02*subset[4,j,k]/15)
        t=WARM+(k+1)*STEP
        o=Order(symbol,t,subset[0,j,k+1],cap,EVENING_WEIGHT)
        rows=fetch(ROOT/f"{symbol}-{t}.json",symbol,"1m",t,day+DAY-STEP+60000,241,download)
        bars=decode(o,rows)
        reconcile(bars,subset[:,j,k+1:k+17])
        orders.append((t,[(o,bars)]))
    return orders


def run(download):
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    if download and market.current_time()<END:
        raise ValueError("Test requires all completed UTC days")
    a=prices(download)
    orders=book(a,download)
    print("Verified",len(orders),"evening windows",flush=True)
    results,ledger=[],[]
    for mode in MARKETS:
        stats,days,_,trades=replay(orders,{},"stopped",mode,BOUNDARY,END,
                                   reversal=Exit("extra",lead=30,target=TAKE))
        wins,losses,net,*_=metrics(days)
        c=Costs(slip=mode.slip)
        btc=a[3,0,-1]/a[0,0,96]*c.sell/c.buy-1
        if not math.isclose(stats[2],net,abs_tol=1e-10):
            raise ValueError("December account mismatch")
        results.append([mode.label,len(orders),wins,losses,net,stats[4],stats[6],btc,
                        CAPITAL*(1+net),*attribution(trades,mode)])
        ledger.extend([mode.label,r[0],r[1],r[2],r[5],r[7],r[9],days[r[1][:10]]] for r in trades)
        print(mode.label,wins,losses,f"{net:+.3%}",f"DD {stats[4]:.3%}",f"BTC {btc:+.3%}")
    save_csv(OUT/"summary.csv","market days wins losses net dd unfinished btc balance filled volume "
             "gross fees slip pnl break_even_per_side",results)
    save_csv(OUT/"trades.csv","market pair entry_utc last_sale_utc paid reason pnl daily_net",ledger)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    run(parser.parse_args().download)
