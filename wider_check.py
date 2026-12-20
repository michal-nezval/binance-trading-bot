"""Use only closed public 15-minute bars for the 24-pair evening warning."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import numpy as np

from daily_policy import EVENING
from daily_switch import evaluate,schedule
from december_check import WARM,BOUNDARY,END,prices,book
from exits import MARKETS
import market
from market import STEP,utc
from report import atomic,save_csv
from spot_archive import DAY
from walkforward import candidates
from wider_reversal import GROUPS,OUT,size

ROOT=Path("data/wider")


def warning(a):
    """First qualifying closed bar today. The preceding 96 bars warm up volume."""
    if (a.ndim!=3 or a.shape[:2]!=(6,8) or not 96<a.shape[2]<=96+EVENING//STEP
            or not np.isfinite(a).all()):
        raise ValueError("Incomplete warning history")
    events=candidates(a)
    hits=np.flatnonzero(events.peer & (events.time>=96))
    if not len(hits):
        return None
    j=hits[0]
    return int(events.time[j]-95),int(events.asset[j])


def load(asset,start,end,download):
    if asset not in sum(GROUPS.values(),()) or start%DAY or end%STEP or not 0<end-start<=20*DAY:
        raise ValueError("Invalid public market interval")
    path=ROOT/f"{asset}-{start}-{end}.json"
    if path.exists():
        rows=json.loads(path.read_text(encoding="utf-8"))
    elif download:
        rows=[]
        for t in range(start,end,1000*STEP):
            right=min(end,t+1000*STEP)
            rows.extend(market.get("klines",symbol=asset+"USDT",interval="15m",
                        startTime=t,endTime=right-1,limit=(right-t)//STEP))
    else:
        raise FileNotFoundError(path)
    bars=market.parse(rows,start)
    if len(bars)!=(end-start)//STEP:
        raise ValueError("Missing candles "+asset)
    a=np.array([[b.open,b.high,b.low,b.close,float(r[7]),float(r[10])]
                for b,r in zip(bars,rows,strict=True)]).T
    if not np.isfinite(a).all() or np.any((a[5]<0)|(a[4]<a[5])):
        raise ValueError("Invalid turnover")
    if not path.exists():
        atomic(path,json.dumps(rows))
    return a


def observe(start,end,download):
    assets=sum(GROUPS.values(),())
    with ThreadPoolExecutor(max_workers=3) as pool:
        data=dict(zip(assets,pool.map(lambda a:load(a,start,end,download),assets),strict=True))
    for day in range(start+DAY,end,DAY):
        k=(day-DAY-start)//STEP
        right=min(end,day+EVENING)
        hits=[]
        for name,group in GROUPS.items():
            event=warning(np.stack([data[a][:,k:(right-start)//STEP] for a in group],axis=1))
            if event:
                i,j=event
                hits.append((day+i*STEP,name,group[j]))
        yield day,right,min(hits) if hits else None


def run(download,today):
    ROOT.mkdir(exist_ok=True,parents=True)
    OUT.mkdir(exist_ok=True,parents=True)
    now=market.current_time() if download else END
    if today and not download:
        raise ValueError("Current observations require fresh public time")
    start,end=WARM,END
    if today:
        start=now//DAY*DAY-DAY
        end=min(now//STEP*STEP,start+DAY+EVENING)
    if now<end or end<=start+DAY:
        raise ValueError("No complete observation")
    events=list(observe(start,end,download))
    flagged={d for d,_,hit in events if hit}
    save_csv(OUT/("current.csv" if today else "december_dates.csv"),
             "day observed_until_utc first_warning_utc group asset",
             [[utc(day)[:10],utc(right),utc(hit[0]) if hit else "",*(hit[1:] if hit else ("",""))]
              for day,right,hit in events])
    print(utc(end),len(events),"days",[(utc(hit[0]),hit[2]) for _,_,hit in events if hit],flush=True)
    if today:
        return
    bars,orders={},[]
    for t,((o,b),) in book(prices(False),False):
        bars[o.pair,t]=b
        orders.append(o)
    rows=[]
    for mode in MARKETS[:2]:
        for label,skip in (("original",set()),("skip",flagged)):
            plan=list(schedule({},[o for o in orders if o.time//DAY*DAY not in skip],True))
            stats,_=evaluate(plan,{},bars,mode,BOUNDARY,right=END,size_rule=size)
            rows.append([mode.label,label,*stats[:4],stats[5]])
            print(mode.label,label,stats[0],stats[1],f"{stats[3]:+.4%}")
    save_csv(OUT/"december.csv","market rule active wins losses net dd",rows)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    p.add_argument("--today",action="store_true")
    args=p.parse_args()
    run(args.download,args.today)
