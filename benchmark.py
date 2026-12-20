"""Compare the existing paper strategy research ledgers with buy-and-hold BTC."""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone
from itertools import groupby
from pathlib import Path

import numpy as np
import market
from market import STEP, stamp, utc
from engine import CAPITAL, Costs
from report import atomic,save_csv
from spot_archive import ASSETS, DAY, months, read_month
from walkforward import candidates, EVAL, END, OUT as RESEARCH
from flow_stress import minute_data, SCENARIOS, slices
from minute_audit import timestamp

OUT=Path("reports/bitcoin")
CACHE=Path("data/btc-comparison.json")
FIRST=stamp(EVAL+"-01")
BOUNDARY=stamp(END+"-01")


def download():
    cutoff=market.current_time()//STEP*STEP
    def series(asset):
        t=BOUNDARY-DAY
        result=[]
        while t<cutoff:
            stop=min(t+STEP*1000,cutoff)
            page=market.get("klines",symbol=asset+"USDT",interval="15m",
                            startTime=t,endTime=stop-1,limit=(stop-t)//STEP)
            bars=market.parse(page,t)
            if bars[-1].t>=stop:
                raise ValueError("Unexpected candle")
            result.extend(page)
            t=bars[-1].t+STEP
        return result
    with ThreadPoolExecutor(max_workers=4) as pool:
        data={a:r for a,r in zip(ASSETS,pool.map(series,ASSETS))}
    atomic(CACHE,json.dumps([cutoff,data]))


def current():
    cutoff,data=json.loads(CACHE.read_text(encoding="utf-8"))
    warm=BOUNDARY-DAY
    a=np.empty((6,len(ASSETS),(cutoff-warm)//STEP))
    for j,key in enumerate(ASSETS):
        bars=market.parse(data[key],warm)
        if bars[-1].t+STEP!=cutoff:
            raise ValueError("Incomplete panel")
        for i,(b,r) in enumerate(zip(bars,data[key],strict=True)):
            if not 0<=float(r[10])<=float(r[7])<float("inf"):
                raise ValueError("Invalid volume")
            a[:,j,i]=b.open,b.high,b.low,b.close,float(r[7]),float(r[10])
    e=candidates(a)
    for i in np.flatnonzero(e.peer):
        print("Signal",utc(warm+int(e.time[i])*STEP),ASSETS[e.asset[i]])
    return cutoff,a,e

MODELS=(("reserve","adaptive"),("size50","reserve"),("size95","reserve"))


def ledger_path(label,scenario,cutoff):
    folder=RESEARCH/"main"
    with (folder/(label+".csv")).open(encoding="utf-8") as file:
        trades=list(csv.DictReader(file))
    with (folder/(label+"-event_days.csv")).open(encoding="utf-8") as file:
        expected={r["day_utc"]:float(r["equity"]) for r in csv.DictReader(file)
                  if r["scenario"]==scenario}
    case=next(s for s in SCENARIOS if s.name==scenario)
    curve=np.full((cutoff-FIRST)//STEP,CAPITAL)
    cash=reference=CAPITAL
    days=[]
    for entry,group in groupby(trades,key=lambda r:r["entry_utc"]):
        batch=list(group)
        t=timestamp(entry)
        first=(t-FIRST)//STEP
        bars=[minute_data(r) for r in batch]
        marks=[0.]*len(bars[0])
        for r,series in zip(batch,bars,strict=True):
            if len(series)!=len(marks):
                raise ValueError("Mismatched group")
            slices(series,cash*(float(r["basis"])/reference),case,marks)
        for k in range(14,len(marks)-1,15):
            curve[first+k//15]=cash+marks[k]
        cash+=marks[-1]
        curve[first+(len(marks)-1)//15:]=cash
        reference+=sum(float(r["pnl"]) for r in batch)
        if abs(cash-expected[entry[:10]])>1e-6:
            raise ValueError("Minute replay disagrees with ledger")
        days.append(t)
    return curve,np.array(days)


def prices(cutoff,a):
    closes=np.full((cutoff-FIRST)//STEP,np.nan)
    opens=closes.copy()
    for m in months(EVAL,END):
        for b in read_month("BTC",m):
            i=(b.t-FIRST)//STEP
            opens[i]=b.open
            closes[i]=b.close
    opens[(BOUNDARY-FIRST)//STEP:]=a[0,0,96:]
    closes[(BOUNDARY-FIRST)//STEP:]=a[3,0,96:]
    return opens,closes


def dd(series):
    path=np.r_[1.,series]
    return np.max(1-path/np.maximum.accumulate(path))


def switch_path(cutoff,cl,folder):
    # Appending flat returns is valid only if there are no additional triggers.
    for day in range(BOUNDARY,cutoff,DAY):
        i=(day-FIRST)//STEP-1
        if cl[i]/cl[i-7*96]>1.05 and cl[i]/cl[i-30*96]>1.10:
            raise ValueError("New momentum signal. Extend the minute test first.")
    curve=np.full(len(cl),CAPITAL)
    last=0
    with (folder/"quarter_marks.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if r["model"]!="switch":
                continue
            i=(timestamp(r["close_utc"])-FIRST)//STEP-1
            if i<last or i>=len(curve):
                raise ValueError("Invalid mark order")
            if i>last:
                curve[last:i]=curve[last-1] if last else CAPITAL
            curve[i]=float(r["equity"])
            last=i+1
    curve[last:]=curve[last-1]
    with (folder/"switch-minutes.csv").open(encoding="utf-8") as file:
        trades=list(csv.DictReader(file))
    if not np.isclose(CAPITAL+sum(float(t["pnl"]) for t in trades),curve[-1],rtol=1e-10):
        raise ValueError("Inconsistent adaptive equity curve")
    return curve,np.unique([timestamp(t["entry_utc"]) for t in trades if float(t["qty"])>0])


def periods(cutoff):
    stop=datetime.fromtimestamp(cutoff/1000,timezone.utc)
    for year in range(2022,stop.year+1):
        left=stamp(f"{year}-01-01")
        right=min(stamp(f"{year+1}-01-01"),cutoff)
        if right>left:
            yield str(year),left,right
    yield "12m",int(stop.replace(year=stop.year-1).timestamp()*1000),cutoff
    yield "3y",int(stop.replace(year=stop.year-3).timestamp()*1000),cutoff
    yield "total",FIRST,cutoff


def report():
    cutoff,a,e=current()
    if e.peer.any():
        raise ValueError("New signals observed. Extend the minute ledgers before publishing.")
    op,cl=prices(cutoff,a)
    models={name:ledger_path(name,case,cutoff) for name,case in MODELS}
    folder=OUT.parent/"regime"/"main"
    if (folder/"quarter_marks.csv").exists():
        models["switch"]=switch_path(cutoff,cl,folder)
    rows=[]
    for label,start,end in periods(cutoff):
        i,j=(start-FIRST)//STEP,(end-FIRST)//STEP
        prices_in_range=cl[i:j]
        gross=prices_in_range[np.isfinite(prices_in_range)]/op[i]
        if not np.isfinite(op[i]) or not np.isfinite(cl[j-1]):
            raise ValueError("Missing benchmark endpoints")
        btc=gross*Costs().sell/Costs().buy
        days=(end-start)/DAY
        print(label,utc(start),utc(end),op[i],cl[j-1])
        for model in ["BTC",*models]:
            if model=="BTC":
                path,count=btc,1
            else:
                curve,times=models[model]
                path=curve[i:j]/(curve[i-1] if i else CAPITAL)
                count=np.count_nonzero((times>=start)&(times<end))
            value=path[-1]
            annual=value**(365.2425/days)-1 if days>=365 else None
            row=[label,utc(start),utc(end),model,int(count),value-1,annual,dd(path),CAPITAL*value,
                 value-btc[-1],gross[-1]-1]
            rows.append(row)
            print(model,count,*(f"{x:+.2%}" if x is not None else "-" for x in row[5:8]),
                  f"{row[8]:.2f}")
    OUT.mkdir(exist_ok=True,parents=True)
    save_csv(OUT/"annual.csv",
             "period start_utc end_utc model entry_days net cagr dd_15m final_usdt vs_btc btc_gross",rows)
    points=[]
    # Keep every selected start and end, plus midnight values inside each period.
    times={s for _,s,_ in periods(cutoff)}|set(range(FIRST,cutoff,DAY))|{cutoff}
    for t in sorted(times):
        i=(t-FIRST)//STEP
        last=float(cl[i-1]) if i and np.isfinite(cl[i-1]) else None
        opening=float(op[i]) if i<len(op) and np.isfinite(op[i]) else None
        points.append([utc(t),opening,last,*[curve[i-1] if i else CAPITAL for curve,_ in models.values()]])
    template=Path(__file__).with_name("benchmark.html").read_text(encoding="utf-8-sig")
    atomic(OUT/"index.html",template.replace("__BENCHMARK__",json.dumps(
        [rows,points,Costs().sell/Costs().buy],allow_nan=False)))
    return rows,op,cl,models,cutoff


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--refresh",action="store_true")
    args=p.parse_args()
    if args.refresh:
        download()
    report()
