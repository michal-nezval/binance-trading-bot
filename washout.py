"""Second selloff leg after the first broad hourly decline of the UTC day."""
import math
import numpy as np

from breadth import history
from exits import Order
from market import STEP, utc
from minute_spot import DEV, CHECK, MINUTE
from regime_minute import archive
from regime_test import ORIGIN
from report import save_csv
from selloff import OUT, scan, inputs, evaluate, race, THRESHOLDS
from spot_archive import ASSETS, DAY

FOLDER=OUT/"second"


def signal(bars,anchor,confirm):
    """Return elapsed minutes at the close, before modeled execution delay."""
    low=anchor
    for i,b in enumerate(bars[:60],1):
        close=b[3]
        low=min(low,close)
        if low<=.97*anchor and (not confirm or close>=1.01*low):
            return i
    return None


def first_daily(a,cut,blocked):
    watched={}
    for t,falling,active in scan(a,cut):
        d=ORIGIN+t//96*DAY
        if d not in blocked:
            watched.setdefault(d,(t,falling,active))
    return watched


def decisions(a,t,confirm,samples):
    start=ORIGIN+(t+1)*STEP
    cutoff=(start//DAY+1)*DAY-4*STEP
    orders=[]
    for asset in DEV+CHECK:
        j=ASSETS.index(asset)
        pair=asset+"USDT"
        bars=samples[pair,start]
        elapsed=signal(bars,a[3,j,t],confirm)
        if elapsed is None or start+elapsed*MINUTE>=cutoff:
            continue
        # Use the most recently completed full quarter-hour and the reserve
        # computed before the broad market move. Never use execution volume here.
        history=a[4,j,t-96:t]
        cap=min(.01*np.quantile(history,.25),.02*a[4,j,t+elapsed//15]/15)
        if math.isfinite(cap) and cap>=10:
            orders.append(Order(pair,start+elapsed*MINUTE,bars[elapsed][0],float(cap),.20))
    if not orders:
        return []
    # First confirmed pair. Ties are resolved by the declared asset order.
    return [min(orders,key=lambda o:o.time)]


def run():
    base,periods,trend,blocked=inputs()
    a=history("main")
    FOLDER.mkdir(exist_ok=True,parents=True)
    watches={cut:first_daily(a,cut,blocked) for cut in THRESHOLDS}
    times=sorted({t for watch in watches.values() for t,_,_ in watch.values()})
    plans={"original":{}}
    cache={}
    events={}
    for t in times:
        start=ORIGIN+(t+1)*STEP
        samples={}
        for asset in DEV+CHECK:
            o=Order(asset+"USDT",start,float(a[0,ASSETS.index(asset),t+1]),0.,0.)
            samples[o.pair,start]=archive(o)
        for confirm in (False,True):
            orders=decisions(a,t,confirm,samples)
            events[t,confirm]=orders
            for o in orders:
                cache[o.pair,o.time]=samples[o.pair,start][(o.time-start)//MINUTE:]
    evidence=[]
    for cut,watch in watches.items():
        for confirm in (False,True):
            rule=str(round(cut*100))+("_rebound" if confirm else "_fall")
            choices={d:(events[t,confirm],n,v) for d,(t,n,v) in watch.items() if events[t,confirm]}
            used=plans[rule]=race(base,blocked,choices)
            for d,orders in used.items():
                o=orders[0]
                start=ORIGIN+(watch[d][0]+1)*STEP
                evidence.append([rule,o.pair,utc(start),utc(o.time),(o.time-start)//MINUTE,
                                 *watch[d][1:],o.open,o.capacity])
    save_csv(FOLDER/"signals.csv","rule pair shock_end planned_utc wait_min falling active open capacity",evidence)
    evaluate(FOLDER,plans,base,trend,periods,cache)


if __name__=="__main__":
    run()
