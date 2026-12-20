"""Historical time from a morning start to the next simulated purchase on account 11."""
from bisect import bisect_left
import csv
import math
import statistics

from market import STEP, stamp, utc
from minute_audit import MINUTE,timestamp
from regime_test import FIRST,LAST,ORIGIN,SPLIT
from report import save_csv
from rotation_data import panel,POOL
from spot_archive import DAY,HALTS
from strength_plan import OUT,btc_closes

HORIZON=60


def wait(entries,start):
    # A new account must witness the entire signal candle and the waiting candle.
    # The minute replay buys in minute +1 after the planned boundary.
    j=bisect_left(entries,start+2*STEP+MINUTE)
    if j==len(entries) or entries[j]>start+HORIZON*DAY:
        return None
    return (entries[j]-start)/DAY


def summary(sample):
    values=sorted(x if x is not None else math.inf for x in sample)
    if not values:
        raise ValueError("Empty historical group")
    def percentile(p):
        x=values[math.ceil(p*len(values))-1]
        return x if math.isfinite(x) else None
    return [len(values),percentile(.25),percentile(.5),percentile(.75),
            *(sum(x<=d for x in values)/len(values) for d in (1,7,14,30,60))]


def run():
    btc=btc_closes(panel()[3,POOL.index("BTC")],ORIGIN)
    with (OUT/"trades.csv").open(encoding="utf-8") as file:
        dates=sorted({timestamp(r["entry_utc"]) for r in csv.DictReader(file)
                     if r["basket"]=="main" and r["rule"]=="both" and
                     r["market"]=="normal" and float(r["qty"])>0})
    groups={key:[] for key in ("all","recent","down_week_month","down_week_month20")}
    audit=[]
    # Fix the same UTC time for all dates. Require full follow-up even for short horizons.
    for day in range(FIRST,LAST-HORIZON*DAY,DAY):
        if day in HALTS:
            continue
        start=day+7*60*MINUTE+10*MINUTE
        i=(day-ORIGIN)//STEP-1
        week,month=(btc[i]/btc[i-d*96]-1 for d in (7,30))
        delta=wait(dates,start)
        groups["all"].append(delta)
        if day>=SPLIT:
            groups["recent"].append(delta)
        if week<0 and month<0:
            groups["down_week_month"].append(delta)
            if month<=-.20:
                groups["down_week_month20"].append(delta)
        audit.append([utc(start),week,month,delta])
    out=[]
    for key,values in groups.items():
        row=[key,*summary(values)]
        print(*row)
        out.append(row)
    gaps=[(t-s)/DAY for s,t in zip(dates,dates[1:])]
    print("batches",len(dates),"median gap",statistics.median(gaps),"longest gap",max(gaps))
    save_csv(OUT/"wait.csv","group starts q25_days median_days q75_days within1 within7 within14 within30 within60",out)
    save_csv(OUT/"starts.csv","start_utc btc_week btc_month wait_days_censored_at_60",audit)


if __name__=="__main__":
    run()
