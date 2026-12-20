"""Reconcile entry windows and compare holding half back versus retrying unsold budget."""
import csv
import math

from breadth import PERIODS
from exits import MARKETS
from exit_sensitivity import resample,sensitivity
from market import utc
from regime_test import FIRST,LAST
from report import save_csv
from second_replay import Trial,simulate
from spot_archive import DAY,months
from strength_plan import OUT
from strength_seconds import prepare


def run():
    plans=prepare()
    with (OUT/"seconds.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["volume"],r["rule"],r["period"]):r for r in csv.DictReader(file)}
    idx=resample(len(list(months(utc(FIRST)[:7],utc(LAST)[:7]))))
    summary,changes,calendar=[],[],[]
    for market in MARKETS[:2]:
        for side in (False,True):
            mode="side" if side else "total"
            daily={}
            for label,key in (("current","both"),("larger","strict_boost")):
                book,trend=plans[key]
                for policy in ("minute","retry","split"):
                    trial=Trial(10,60 if policy=="minute" else 120,side,True,split=policy=="split")
                    for period,left,right in (*PERIODS,("skip_nov24",FIRST,LAST)):
                        groups=[g for g in book if left<=g[0]<right and not
                                (period=="skip_nov24" and utc(g[0]).startswith("2024-11"))]
                        stats,days,log=simulate(groups,trend,trial,market,cooldown=True)
                        rate=(1+stats[1])**(365.2425*DAY/(right-left))-1
                        if policy!="split" and period in ("full","recent"):
                            rule=("strict" if policy=="minute" else "long")+("_boost" if label=="larger" else "")
                            ref=refs[market.label,mode,rule,period]
                            if not math.isclose(rate,float(ref["cagr"]),abs_tol=1e-10):
                                raise ValueError("Entry simulation changed")
                        continued=sum(row[5] is not None and row[5]>=70 for row in log)
                        summary.append([market.label,mode,label,policy,period,*stats,rate,continued])
                        if period=="full":
                            daily[label,policy]=days
                            print(market.label,mode,label,policy,f"{rate:.2%}",f"{stats[2]:.2%}",continued,flush=True)
                            for year in range(2022,2027):
                                net=math.prod(1+x for d,x in days.items() if d.startswith(str(year)))-1
                                calendar.append([market.label,mode,label,policy,year,net])
            for (label,policy),days in daily.items():
                if label=="current" and policy=="minute":
                    continue
                changes.append([market.label,mode,label,policy,*sensitivity(daily["current","minute"],days,idx)])
    save_csv(OUT/"entry_split.csv","market volume size policy period trades net dd ex3 unfinished filled cagr after60",summary)
    save_csv(OUT/"entry_change.csv","market volume size policy difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",changes)
    save_csv(OUT/"entry_years.csv","market volume size policy year net",calendar)


if __name__=="__main__":
    run()
