"""Finer replay of a strategy chosen at UTC midnight. Public price/volume data only."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import math
from itertools import groupby

import numpy as np
from exits import (OUT as EXITS, Order, Exit, SERIES, bars_for, prepare, simulate,
                   MARKETS, timestamp)
from market import STEP, stamp, utc
from minute_spot import DEV, CHECK, MINUTE, read
from regime_test import OUT, FIRST, LAST, SPLIT, START, END
from report import save_csv
from spot_archive import DAY, months
from exit_sensitivity import resample, sensitivity

LABEL="main"
OUTPUT=OUT/LABEL


def orders(path):
    with path.open(encoding="utf-8") as file:
        return [Order(r["pair"],timestamp(r["planned_utc"]),float(r["open"]),
                      float(r["capacity"]),float(r["weight"])) for r in csv.DictReader(file)]


@lru_cache(maxsize=6)
def month(asset,m):
    return read(asset,m)


def archive(order):
    key=order.pair[:-4]
    m=utc(order.time)[:7]
    left=(order.time-stamp(m+"-01"))//MINUTE
    right=left+(DAY-STEP-order.time%DAY)//MINUTE+1
    data=month(key,m)[left:right]
    if len(data)!=right-left or not np.isfinite(data).all() or not math.isclose(data[0,0],order.open,rel_tol=1e-8):
        raise ValueError(f"Bad archive at {key} {utc(order.time)}")
    op,hi,lo,close,base,quote,count,buy=data.T
    vwap=np.divide(quote,base,out=op.copy(),where=base>0)
    return list(zip(op,hi,lo,close,quote,vwap,base,buy))


def prepare_leaders(entries,download):
    missing=[o for o in entries if o.pair[:-4] not in DEV+CHECK]
    if download:
        SERIES.mkdir(exist_ok=True,parents=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for i,_ in enumerate(pool.map(lambda o:bars_for(o,True),missing),1):
                if not i%40:
                    print(i,len(missing),flush=True)
    return [(t,[(o,archive(o) if o.pair[:-4] in DEV+CHECK else bars_for(o)) for o in group])
            for t,group in groupby(entries,key=lambda o:o.time)]


def combine(reversal,leaders,selected=None):
    if selected is None:
        selected={t//DAY for t,batch in leaders}
    return sorted(leaders+[(t,batch) for t,batch in reversal if t//DAY not in selected])


def paired(all_days,output=OUTPUT,start=START,end=END):
    samples=resample(len(list(months(start,end))))
    length=(stamp(end+"-01")-stamp(start+"-01"))//DAY
    result=[]
    for market in MARKETS:
        def series(model):
            return {d:v for name,m,d,v in all_days if m==market.label and name==model}
        a,b=series("base"),series("switch")
        days=sorted(set(a)|set(b))
        diff=sensitivity({d:a.get(d,0.) for d in days},{d:b.get(d,0.) for d in days},samples,
                         start=start,end=end,days=length)
        result.append([market.label,*diff])
    save_csv(output/"paired.csv",
             "market cagr_difference difference_p05 difference_p95 difference_ex3 cagr_p05 cagr_p95 removed_days",
             result)


def run(download):
    leaders=prepare_leaders(orders(OUTPUT/"orders.csv"),download)
    rev=prepare(orders(EXITS/LABEL/"orders.csv"))
    with (OUTPUT/"signals.csv").open(encoding="utf-8") as file:
        selected={stamp(r["date"])//DAY for r in csv.DictReader(file) if r["leaders"]}
    override={t:Exit("day",hold=1440) for t,batch in leaders}
    summary=[]
    all_days=[]
    marks=[]
    for model,groups in (("base",rev),("leaders",leaders),("switch",combine(rev,leaders,selected))):
        for market in MARKETS:
            for period,start,end in [("early",FIRST,SPLIT),("recent",SPLIT,LAST),("full",FIRST,LAST)]:
                subset=[g for g in groups if start<=g[0]<end]
                def sample(t,curve):
                    for i in range(14,len(curve)-1,15):
                        marks.append([model,utc(t+(i+1)*MINUTE),curve[i]])
                    marks.append([model,utc(t+(len(curve)-1)*MINUTE+STEP),curve[-1]])
                record=sample if market.label=="normal" and period=="full" else None
                row,log,days=simulate(subset,Exit("time"),market,overrides=override if model!="base" else None,
                                      record=record)
                row[5]=(1+row[4])**(365.2425*DAY/(end-start))-1
                monthly={}
                for d,x in days.items():
                    monthly[d[:7]]=monthly.get(d[:7],1)*(1+x)
                best=max(monthly,key=monthly.get)
                ex_month=(1+row[4])/monthly[best]-1
                summary.append([model,period,market.label,*row[2:],best,monthly[best]-1,ex_month])
                if market.label=="normal" or period=="full":
                    print(model,period,market.label,*row[2:4],*(f"{v:+.2%}" for v in row[4:8]),
                          row[8],best,f"{ex_month:+.2%}",flush=True)
                if period=="full":
                    all_days.extend([model,market.label,d,x] for d,x in days.items())
                    if market.label=="normal":
                        save_csv(OUTPUT/(model+"-minutes.csv"),
                                 "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",log)
    save_csv(OUTPUT/"execution.csv",
             "model period market trades days net cagr minute_dd ex3 unfinished best_month best_return ex_best_month",summary)
    save_csv(OUTPUT/"returns.csv","model market date return",all_days)
    save_csv(OUTPUT/"quarter_marks.csv","model close_utc equity",marks)
    paired(all_days)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    run(p.parse_args().download)
