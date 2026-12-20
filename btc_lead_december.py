"""Extend the BTC selloff test to December 1-18 without changing the historical cutoff."""
import argparse
import csv
import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from blind import reconcile
from btc_lead import OUT,detect,rank,execution_bars
from daily_policy import SYMBOLS,EVENING_WEIGHT,TAKE
from daily_target import metrics
from december_check import BOUNDARY,END,WARM,fetch,prices,book,OUT as REF,ROOT
from exits import MARKETS,Exit,Order
from market import STEP,utc
from minute_spot import MINUTE,parse
from report import save_csv
from risk_replay import replay
from spot_archive import ASSETS,DAY

FOLDER=OUT/"fall"/"december"


def load_day(asset,day,data,online):
    rows=[]
    for i in (0,1000):
        start=day+i*MINUTE
        n=min(1440-i,1000)
        path=ROOT/f"impulse-{asset}-{start}.json"
        rows.extend(fetch(path,asset+"USDT","1m",start,start+n*MINUTE,n,online))
    blob="".join(",".join(map(str,row))+"\n" for row in rows).encode("ascii")
    raw=parse(blob,day,day+DAY)
    op,hi,lo,cl,base,quote,_,buy=raw.T
    bars=np.column_stack((op,hi,lo,cl,quote,op,base,buy))
    k=(day-WARM)//STEP
    reconcile(np.vstack([bars,bars[-1]]),data[:,ASSETS.index(asset),k:k+96])
    return raw


def run(online):
    FOLDER.mkdir(exist_ok=True,parents=True)
    data=prices(False)
    fallback=book(data,False)
    alt={}
    with ThreadPoolExecutor(max_workers=2) as pool:
        days=list(range(BOUNDARY,END,DAY))
        for day,btc in zip(days,pool.map(lambda d:load_day("BTC",d,data,online),days),strict=True):
            picks=[p for p in detect(btc,fall=True) if p[:2]==("flow",.01)]
            if not picks:
                continue
            (_,_,d,rise,_,_),=picks
            raw=np.stack([load_day(s,day,data,online) for s in SYMBOLS])
            j,move=rank(raw,d)[0]
            asset=SYMBOLS[j]
            t=day+d*MINUTE
            k=(t-WARM)//STEP
            prev=data[4,ASSETS.index(asset),k-96:k]
            cap=min(.01*np.quantile(prev,.25),.02*prev[-1]/15)
            series=execution_bars(raw[j],d)
            order=Order(asset+"USDT",t,float(series[0,0]),cap,EVENING_WEIGHT)
            alt[day]=(t,[(order,series)],rise-move)
            print(utc(t),asset,f"{rise:+.3%}",f"{move:+.3%}",flush=True)
    with (REF/"summary.csv").open(encoding="utf-8") as file:
        refs={r["market"]:r for r in csv.DictReader(file)}
    rows,log=[],[]
    for mode in MARKETS:
        for name in ("original","weakest","oversold"):
            chosen={d:v for d,v in alt.items() if name=="weakest" or (name=="oversold" and v[2]>0)}
            entries=[chosen[t//DAY*DAY][:2] if t//DAY*DAY in chosen else (t,g) for t,g in fallback]
            overrides={t:Exit("impulse",hold=210+mode.delay) for t,_,_ in chosen.values()}
            stats,daily,_,trades=replay(entries,overrides,"stopped",mode,BOUNDARY,END,
                                        reversal=Exit("extra",lead=30,target=TAKE))
            wins,losses,net,*_=metrics(daily)
            if name=="original" and not math.isclose(net,float(refs[mode.label]["net"]),abs_tol=1e-10):
                raise ValueError("December reference changed")
            rows.append([mode.label,name,len(chosen),wins,losses,net,stats[4],stats[6]])
            for (t,_),r in zip(entries,trades,strict=True):
                log.append([mode.label,name,utc(t),int(t in overrides),r[0],r[1],r[2],r[5],r[7],r[9]])
            print(mode.label,name,len(chosen),wins,losses,f"{net:+.3%}",flush=True)
    save_csv(FOLDER/"summary.csv","market rule replaced wins losses net dd unfinished",rows)
    save_csv(FOLDER/"trades.csv","market rule planned_utc impulse pair entry_utc last_sale_utc paid reason pnl",log)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    run(p.parse_args().download)
