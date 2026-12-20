"""Verify daily retry budgets, derive net returns and resample matched calendar quarters."""
import csv
import math
from collections import defaultdict

from daily_retry import OUT
from engine import CAPITAL
from exit_sensitivity import resample,sensitivity
from exits import START,END
from market import utc
from minute_spot import MINUTE
from report import save_csv
from spot_archive import months


def read(name):
    with (OUT/name).open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def cash_returns(trades,summary,retries):
    seen=set()
    pnl=defaultdict(float)
    active=set()
    for r in trades:
        day=r["day"]
        paid=float(r["paid"])
        if float(r["residual"])>1e-10 or paid<0:
            raise ValueError("Incomplete trade")
        if paid>0:
            active.add(day)
        if r["extra"]=="0":
            key=r["pair"],r["entry_utc"]
            if key in retries:
                if key in seen or not paid>retries[key]>0:
                    raise ValueError("Missing or repeated first purchase")
                seen.add(key)
        pnl[day]+=float(r["pnl"])
    if (seen!=retries.keys() or int(summary["retries"])!=len(seen) or
            not math.isclose(math.fsum(retries.values()),float(summary["spent"]),abs_tol=1e-8)):
        raise ValueError("Unmatched retries")
    cash=CAPITAL
    returns={}
    for day,net in sorted(pnl.items()):
        returns[day]=net/cash
        cash+=net
    if (len(active)!=int(summary["active"]) or sum(v>0 for v in returns.values())!=int(summary["wins"]) or
            not math.isclose(cash/CAPITAL-1,float(summary["net"]),abs_tol=1e-9)):
        raise ValueError("Incorrect daily totals")
    return returns


def run():
    trades=defaultdict(list)
    purchases=defaultdict(dict)
    for r in read("trades.csv"):
        trades[r["market"],r["size"],r["entry"]].append(r)
    for r in read("purchases.csv"):
        fills=purchases[r["market"],r["size"],"retry"]
        when=int(r["planned_ms"])
        key=r["pair"],utc(when)
        if key in fills or int(r["retry_ms"])-when!=MINUTE:
            raise ValueError("Invalid retry time")
        fills[key]=-float(r["cash_change"])
    rates,days={},{}
    for s in read("summary.csv"):
        if s["period"]!="full":
            continue
        k=s["market"],s["size"],s["entry"]
        rates[k]=float(s["cagr"])
        days[k]=cash_returns(trades[k],s,purchases[k])
    idx=resample(len(list(months(START,END))))
    rows=[]
    for k in days:
        mode,size,case=k
        if case!="retry":
            continue
        other=mode,size,"first"
        result=sensitivity(days[other],days[k],idx)
        if not math.isclose(result[0],rates[k]-rates[other],abs_tol=1e-10):
            raise ValueError("Unexpected annualized difference")
        rows.append([mode,size,*result])
        print(mode,size,*(f"{v:+.3%}" for v in result[:4]),result[-1])
    save_csv(OUT/"sensitivity.csv","market size difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",rows)


if __name__=="__main__":
    run()
