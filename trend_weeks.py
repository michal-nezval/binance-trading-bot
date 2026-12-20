"""Compare calendar weeks and every rolling seven-day interval on identical dates."""
import math
import statistics
from collections import defaultdict
from datetime import date

from daily_consistency import periods,series,summarize
from engine import CAPITAL
from market import utc
from regime_test import FIRST,SPLIT,LAST
from report import save_csv
from trend_risk import OUT
from weekly_trend_audit import read

ACCOUNTS={"original":20,"own_cooldown":21}


def rolling(days):
    for i in range(len(days)-6):
        run=days[i:i+7]
        if any((b[0]-a[0]).days!=1 for a,b in zip(run,run[1:])):
            raise ValueError("Nonconsecutive trading calendar")
        yield [run[0][0],run[-1][0],sum(d[1] for d in run),
               sum(d[2]>0 for d in run),math.prod(1+d[2] for d in run)-1]


def pair(left,right):
    for a,b in zip(left,right,strict=True):
        if a[:2]!=b[:2]:
            raise ValueError("Unpaired weeks")
        yield [*a[:2],a[2],b[2],a[4],b[4],b[4]-a[4],int(b[4]>0>=a[4]),int(a[4]>0>=b[4])]


def summary(schedule):
    if not schedule:
        raise ValueError("Empty calendar")
    values=[row[-1] for row in schedule]
    wins=[v for v in values if v>0]
    losses=[v for v in values if v<0]
    return [*summarize(schedule),sum(row[2]>0 for row in schedule),
            statistics.median(wins) if wins else None,statistics.median(losses) if losses else None,
            sum(v>=.001 for v in values),sum(v>=.01 for v in values)]


def run():
    def key(r):
        return r["period"],r["market"],r["rule"]
    logs=defaultdict(list)
    for r in read("trades",OUT):
        if r["period"] not in ("full","recent") or r["rule"] not in ACCOUNTS:
            continue
        if float(r["unsold"]) or float(r["paid"]) and r["sale"][:10]!=r["day"]:
            raise ValueError("Unsettled order")
        logs[key(r)].append((date.fromisoformat(r["day"]),float(r["paid"]),float(r["pnl"])))
    refs={key(r):r for r in read("summary",OUT)}
    rows,comparisons=[],[]
    for period,begin in (("full",FIRST),("recent",SPLIT)):
        first,end=[date.fromisoformat(utc(t)[:10]) for t in (begin,LAST)]
        for market in ("normal","thin"):
            paired=defaultdict(list)
            for rule,account in ACCOUNTS.items():
                k=period,market,rule
                days=list(series(logs[k],first,end))
                ref=refs[k]
                if not math.isclose(days[-1][3]/CAPITAL-1,float(ref["net"]),abs_tol=1e-8):
                    raise ValueError("Ending balance mismatch")
                for kind,events in (("week",list(periods(days,"week"))),("rolling",list(rolling(days)))):
                    stats=summary(events)
                    if kind=="week" and stats[:2]!=[int(ref["weeks"]),int(ref["wins"])]:
                        raise ValueError("Weekly score mismatch")
                    rows.append([period,market,account,kind,*stats])
                    paired[kind].append(events)
            for kind,events in paired.items():
                comparisons.extend([period,market,kind,*r] for r in pair(*events))
    save_csv(OUT/"weekly.csv","period market account calendar intervals wins losses flat median worst_start "
             "worst best longest_loss_streak active median_positive median_negative at_least_10bp at_least_1pct",rows)
    save_csv(OUT/"weekly-pairs.csv","period market calendar start end active_days_20 active_days_21 "
             "return_20 return_21 difference added_win lost_win",comparisons)
    print("Verified",len(comparisons),"paired intervals")


if __name__=="__main__":
    run()
