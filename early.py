"""Replay the frozen day-trading rules on the pre-2021 panel, including trading gaps."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np

from engine import CAPITAL, Costs
from exits import Exit, MARKETS, decode, simulate
from market import Bar, STEP, stamp, utc
from minute_audit import MINUTE
from regime_minute import combine, paired
from regime_test import entries
from report import save_csv
from spot_archive import DAY, EARLY, checked_month, fetch, months

ROOT=Path("data/early_minutes")
OUT=Path("reports/early")
URL="https://data.binance.vision/data/spot/daily/klines/"
ORIGIN=stamp("2018-12-01")
START=stamp("2019-01-01")
END=stamp("2021-01-01")
SPLIT=stamp("2020-01-01")
PERIODS=(("2019",START,SPLIT),("2020",SPLIT,END),("full",START,END))


def panel():
    a=np.full((6,len(EARLY),(END-ORIGIN)//STEP),np.nan)
    for j,symbol in enumerate(EARLY):
        for m in months("2018-12","2021-01"):
            start,end,path,rows=checked_month(symbol,m)
            prev=start-STEP
            for r in rows:
                t=r[0]
                if not prev<t<end or t%STEP or r[6]>=t+STEP or (r[6]<t and float(r[5])):
                    raise ValueError(f"Invalid timestamps in {path}")
                prev=t
                if r[6]!=t+STEP-1:
                    continue
                b=Bar(t,*map(float,r[1:5]))
                v,buy=float(r[7]),float(r[10])
                if not 0<=buy<=v<float("inf"):
                    raise ValueError("Invalid turnover")
                a[:,j,(t-ORIGIN)//STEP]=b.open,b.high,b.low,b.close,v,buy
    missing=~np.isfinite(a[0])
    save_csv(OUT/"gaps.csv","asset open_utc",([EARLY[j],utc(ORIGIN+int(k)*STEP)]
             for j,k in zip(*np.nonzero(missing))))
    print("Gaps per pair",missing.sum(1),flush=True)
    return a


def archive(job,*,assets=EARLY,start=START,end=END,root=ROOT):
    pair,day,online=job
    if pair not in {a+"USDT" for a in assets} or day%DAY or not start<=day<end:
        raise ValueError("Bad daily archive request")
    name=f"{pair}-1m-{utc(day)[:10]}.zip"
    path,checksum=root/name,root/(name+".CHECKSUM")
    if online and not (path.exists() and checksum.exists()):
        url=f"{URL}{pair}/1m/{name}"
        sig=fetch(url+".CHECKSUM")
        data=fetch(url)
        if sha256(data).hexdigest()!=sig.decode().split()[0]:
            raise ValueError(name)
        path.write_bytes(data)
        checksum.write_bytes(sig)
    data=path.read_bytes()
    if sha256(data).hexdigest()!=checksum.read_text().split()[0]:
        raise ValueError(name)
    with ZipFile(BytesIO(data)) as z:
        return list(csv.reader(StringIO(z.read(name[:-3]+"csv").decode("ascii"))))


def minutes(order,rows):
    day=order.time//DAY*DAY
    by_time={}
    last=day-MINUTE
    for row in rows:
        t,end=int(row[0]),int(row[6])
        if not last<t<day+DAY or t%MINUTE or end>=t+MINUTE or (end<t and float(row[5])):
            raise ValueError("Invalid minute archive")
        last=t
        if end==t+MINUTE-1:
            by_time[t]=row
    aligned=[]
    missed=[]
    last_close=order.open
    for t in range(order.time,day+DAY-STEP+MINUTE,MINUTE):
        if t in by_time:
            row=by_time[t]
            last_close=float(row[4])
        else:
            # No executable volume in a gap. Mark only at the last observed close.
            missed.append(t)
            row=[t,*([last_close]*4),0,t+MINUTE-1,0,0,0,0]
        aligned.append(row)
    data=decode(order,aligned)
    return data,missed


def generate():
    data=panel()
    states,rev,mom=entries(data,EARLY,data[3,0],ORIGIN,START,END)
    save_csv(OUT/"daily.csv","date weekly monthly leaders",(
        [utc(d)[:10],s.weekly,s.monthly," ".join(s.leaders)] for d,s in states.items()))
    groups=[]
    skipped=[]
    for name,batches in (("base",rev),("leaders",mom)):
        for day,orders in batches.items():
            kept=[]
            for o in orders:
                if not np.isfinite(o.open):
                    skipped.append([name,o.pair,utc(o.time)])
                    continue
                kept.append(o)
            if kept:
                groups.append((name,kept))
    save_csv(OUT/"orders.csv","model pair planned_utc open capacity weight",
             ([label,o.pair,utc(o.time),o.open,o.capacity,o.weight] for label,g in groups for o in g))
    save_csv(OUT/"missed.csv","model pair planned_utc",skipped)
    print("Signals",len(rev),len(mom),"orders",sum(map(lambda x:len(x[1]),groups)),
          "skipped",len(skipped),flush=True)
    return groups,{d//DAY for d in mom},data


def download(groups,**options):
    jobs=sorted({(o.pair,o.time//DAY*DAY,True) for label,g in groups for o in g})
    def check(job):
        try:
            archive(job,**options)
        except Exception as exc:
            return job,str(exc)
    with ThreadPoolExecutor(max_workers=5) as pool:
        failures=[]
        for i,error in enumerate(pool.map(check,jobs),1):
            if error:
                failures.append(error)
                print(error,flush=True)
            if i%50==0:
                print(i,len(jobs),flush=True)
    if failures:
        raise ValueError(f"{len(failures)} missing archives")


def prepare(groups):
    batches={"base":[],"leaders":[]}
    gaps=[]
    for label,orders in groups:
        batch=[]
        for o in orders:
            rows=archive((o.pair,o.time//DAY*DAY,False))
            try:
                bars,missing=minutes(o,rows)
            except ValueError as exc:
                raise ValueError(f"{o.pair} {utc(o.time)}: {exc}") from exc
            batch.append((o,bars))
            gaps.extend([label,o.pair,utc(o.time),utc(t)] for t in missing)
        batches[label].append((orders[0].time,batch))
    save_csv(OUT/"minute_gaps.csv","model pair planned_utc missing_utc",gaps)
    return batches["base"],batches["leaders"]


def btc_hold(data,left,right):
    i,j=(left-ORIGIN)//STEP,(right-ORIGIN)//STEP
    price=data[0,0,i]
    closes=data[3,0,i:j]
    if not (np.isfinite(price) and np.isfinite(closes[-1])):
        raise ValueError("Missing bitcoin endpoint")
    costs=Costs()
    gross=closes[-1]/price-1
    curve=np.r_[1.,closes[np.isfinite(closes)]/price*costs.sell/costs.buy]
    dd=np.max(1-curve/np.maximum.accumulate(curve))
    return price,closes[-1],gross,curve[-1]-1,curve[-1]**(365.2425*DAY/(right-left))-1,dd


def replay(groups,selected,data):
    rev,leaders=prepare(groups)
    override={t:Exit("day",hold=1440) for t,_ in leaders}
    summary=[]
    returns=[]
    references=[]
    for period,left,right in PERIODS:
        ref=btc_hold(data,left,right)
        references.append([period,*ref])
        print("BTC",period,*(f"{v:+.2%}" for v in ref[2:]))
    save_csv(OUT/"btc.csv","period open close gross net cagr dd15m",references)
    for model,signals in (("base",rev),("leaders",leaders),("switch",combine(rev,leaders,selected))):
        for market in MARKETS:
            for period,left,right in PERIODS:
                subset=[g for g in signals if left<=g[0]<right]
                row,log,days=simulate(subset,Exit("time"),market,
                                      overrides=override if model!="base" else None)
                row[5]=(1+row[4])**(365.2425*DAY/(right-left))-1
                if period=="full":
                    returns.extend([model,market.label,d,x] for d,x in days.items())
                    save_csv(OUT/f"{model}-{market.label}.csv",
                             "pair entry_utc last_minute_utc qty buy_vwap basis proceeds reason residual pnl",log)
                summary.append([model,period,market.label,len(log),*row[2:],CAPITAL*(1+row[4])])
                if market.label=="normal" or period=="full":
                    print(model,period,market.label,len(log),*row[2:4],*(f"{v:+.2%}" for v in row[4:8]),row[8])
    save_csv(OUT/"returns.csv","model market date return",returns)
    paired(returns,OUT,"2019-01","2021-01")
    save_csv(OUT/"execution.csv",
             "model period market orders trades days net cagr minute_dd ex3 unfinished equity",summary)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    p.add_argument("--signals-only",action="store_true")
    args=p.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    groups,selected,data=generate()
    if args.download:
        download(groups)
    if not args.signals_only:
        replay(groups,selected,data)
