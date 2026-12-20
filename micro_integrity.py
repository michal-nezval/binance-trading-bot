"""Compare complete one-minute archives against the project's independent 15m archives."""
import math
from minute_spot import DEV, CHECK, START, END, read, EXCLUDED
from micro import OUT
from spot_archive import read_month, months, DAY
from market import STEP, stamp, utc
from report import save_csv


def compare(symbol,month,*,minutes=None):
    a=(read(symbol,month) if minutes is None else minutes).reshape(-1,15,8)
    start=stamp(month+"-01")
    flow={}
    bars=read_month(symbol,month,flow=flow)
    results=[]
    checked=0
    for bar in bars:
        if bar.t//DAY*DAY in EXCLUDED:
            continue
        x=a[(bar.t-start)//STEP]
        quoted=x[x[:,6]>0]
        if len(quoted):
            measured=(quoted[0,0],quoted[:,1].max(),quoted[:,2].min(),quoted[-1,3])
        else:
            measured=(x[0,0],x[:,1].max(),x[:,2].min(),x[-1,3])
        measured=(*measured,x[:,5].sum(),x[:,7].sum())
        expected=(bar.open,bar.high,bar.low,bar.close,*flow[bar.t])
        for key,v,ref in zip(("open","high","low","close","volume","buy"),measured,expected):
            if not math.isclose(v,ref,abs_tol=1e-6 if key in ("volume","buy") else 1e-12,rel_tol=1e-10):
                results.append([symbol,utc(bar.t),key,v,ref,v/ref-1 if ref else None])
        checked+=1
    return checked,results


if __name__=="__main__":
    OUT.mkdir(exist_ok=True,parents=True)
    records=[]
    total=0
    for symbol in DEV+CHECK:
        for month in months(START,END):
            n,rows=compare(symbol,month)
            total+=n
            records.extend(rows)
        print(symbol,total,len(records),flush=True)
    save_csv(OUT/"differences.csv","asset time_utc field minute_sum quarter relative_difference",records)
