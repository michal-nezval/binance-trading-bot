"""Restart the midnight account on six consecutive dates with no previous orders."""
import csv
import math
import statistics
from datetime import date

from book_stress import profile,engine
from daily_switch import evaluate
from exits import MARKETS
from market import utc
from midnight_confirmation import OUT
from midnight_risk import prepare
from prior_size import sizing
from recovery import starts
from regime_test import FIRST,LAST
from report import save_csv
from spot_archive import DAY
from weekly_policy import allowed
from weekly_replay import activity
from weekly_windows import gaps

HEADER=("market month offset start end_exclusive net dd net_ex3 extra_net extra_pnl entries "
        "profitable weeks active wins losses empty_windows max_hours gap_count first_buy")


def windows(begin,end):
    for a,b in starts(begin,end):
        for offset in range(6):
            if b+offset*DAY<=end:
                yield utc(a)[:7],offset,a+offset*DAY,b+offset*DAY


def validate(log,left,right):
    last=None
    for day,extra,pair,entry,sale,paid,reason,remaining,pnl in log:
        d=date.fromisoformat(day).toordinal()
        if not (utc(left)[:10]<=day<utc(right)[:10]) or remaining:
            raise ValueError("Invalid execution window")
        if extra and last is not None and d-last<6:
            raise ValueError("Premature fallback")
        if paid:
            if entry[:10]!=day or sale[:10]!=day or entry>sale:
                raise ValueError("Invalid holding time")
            last=d


def replay(plan,trend,bars,mode,params,left,right):
    book="stress" if mode.label=="thin" else "original"
    executor=engine(book,params,{},trend,[])
    stats,log=evaluate(plan,trend,bars,mode,left,right=right,
                       size_rule=sizing("half_evening",set()),allow_extra=allowed("reserve"),
                       base_executor=executor,extra_executor=executor)
    if stats[9] or stats[10]:
        raise ValueError("Unsettled order or schedule conflict")
    validate(log,left,right)
    (weeks,active,wins,losses,_,empty,_),_=activity(log,left,right)
    spacing=[r[2] for r in gaps(log)]
    extra=[r[-1] for r in log if r[1] and r[5]>0]
    return [stats[3],stats[5],stats[11],stats[6],math.fsum(extra),len(extra),sum(x>0 for x in extra),
            weeks,active,wins,losses,empty,max(spacing),sum(x>168 for x in spacing),
            next(r[3] for r in log if r[5]>0)]


def summary(rows):
    def dist(i):
        values=[r[i] for r in rows]
        return min(values),statistics.median(values),max(values)
    return [len(rows),sum(r[5]>0 for r in rows),*dist(5),max(r[6] for r in rows),
            sum(r[5]>=.30 and r[6]<=.20 for r in rows),sum(r[7]>0 for r in rows),
            sum(r[8]>0 for r in rows),*dist(8),sum(r[12]==r[13] for r in rows),
            sum(r[14]>r[15] for r in rows),sum(r[18]==0 for r in rows),*dist(14)]


def run():
    plan,trend,bars=prepare()
    params=profile()
    with (OUT/"summary.csv").open(encoding="utf-8") as file:
        refs={r["market"]:r for r in csv.DictReader(file) if r["period"]=="full" and r["rule"]=="original"}
    rows,results=[],[]
    for mode in MARKETS[:2]:
        label=mode.label
        ref=refs[label]
        check=replay(plan,trend,bars,mode,params,FIRST,LAST)
        for i,k in ((0,"net"),(1,"dd"),(3,"extra_net"),(4,"pnl"),(5,"entries"),(9,"wins"),(13,"gaps")):
            if not math.isclose(check[i],float(ref[k]),abs_tol=1e-8):
                raise ValueError("Baseline mismatch "+k)
        for month,shift,left,right in windows(FIRST,LAST):
            values=replay(plan,trend,bars,mode,params,left,right)
            rows.append([label,month,shift,utc(left)[:10],utc(right)[:10],*values])
            if len(rows)%48==0:
                print(label,len(rows),flush=True)
        subset=[r for r in rows if r[0]==label]
        for offset in ["all",*range(6)]:
            results.append([label,offset,*summary([r for r in subset if offset=="all" or r[2]==offset])])
        print(results[-7],flush=True)
        save_csv(OUT/"starts.csv",HEADER,rows)
        save_csv(OUT/"annual.csv","market offset starts positive worst median best deepest target positive_ex3 "
                 "positive_extra extra_min extra_median extra_max all_weeks more_wins within_168 "
                 "least_wins median_wins most_wins",results)


if __name__=="__main__":
    run()
