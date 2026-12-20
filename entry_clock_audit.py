"""Compare all scheduled times on the same UTC days with and without size differences."""
from collections import defaultdict
import math

from daily_policy import SLOTS
from engine import Costs
from entry_clock import OUT
from exit_learning_audit import read
from exits import MARKETS
from market import STEP,utc
from report import save_csv

TIMES=tuple(utc((s+1)*STEP)[11:] for s in SLOTS)


def match(records):
    dates=defaultdict(dict)
    for r in records:
        day,slot=r["day"],r["scheduled_utc"]
        debit,credit,pnl=(float(r[k]) for k in ("paid","sold","net"))
        if (slot not in TIMES or slot in dates[day] or not 0<=debit<=125.+1e-8 or credit<0
                or not math.isclose(credit-debit,pnl,abs_tol=1e-7)):
            raise ValueError("Invalid clock trade")
        dates[day][slot]=debit,credit,pnl
    return {d:values for d,values in dates.items() if len(values)==len(TIMES)
            and all(v[0]>0 for v in values.values())}


def run():
    matched=read(OUT/"matched.csv")
    summary=read(OUT/"summary.csv")
    output,possibilities=[],[]
    for market in MARKETS[:2]:
        data=[r for r in matched if r["market"]==market.label]
        c=Costs(slip=market.slip)
        common=match(data)
        for label in ("full","equal","recent"):
            group={day:v for day,v in common.items() if
                   (label!="equal" or all(math.isclose(x[0],125.,abs_tol=1e-7) for x in v.values())) and
                   (label!="recent" or day>="2025")}
            if not group:
                raise ValueError("No matching dates")
            for h in TIMES:
                if label!="equal":
                    ref,=[r for r in summary if (r["market"],r["period"],r["scheduled_utc"])==(market.label,label,h)]
                    all_days=[float(r["net"]) for r in data if r["scheduled_utc"]==h and float(r["paid"])>0
                              and (label=="full" or r["day"]>="2025")]
                    if len(all_days)!=int(ref["buys"]) or not math.isclose(math.fsum(all_days),float(ref["fixed_net"]),abs_tol=1e-7):
                        raise ValueError("Mismatched isolated clock returns")
                paid,sold,net=zip(*(v[h] for v in group.values()))
                gross=math.fsum(sold)/c.sell-math.fsum(paid)/c.buy
                delta=sorted(v[h][2]-v["19:45"][2] for v in group.values())
                output.append([market.label,label,h,len(group),sum(x>0 for x in net),math.fsum(paid),
                               gross,math.fsum(net),math.fsum(delta),math.fsum(delta[:-3])])
            best=[max(x[2] for x in d.values()) for d in group.values()]
            row=[market.label,label,len(group),sum(x<=0 for x in best),math.fsum(best)]
            print(*row)
            possibilities.append(row)
    save_csv(OUT/"common.csv","market period scheduled_utc days wins paid gross net delta_vs_evening delta_ex3",output)
    save_csv(OUT/"potential.csv","market period days nonpositive hindsight_only",possibilities)


if __name__=="__main__":
    run()
