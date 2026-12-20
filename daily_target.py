"""One daily opportunity. Existing signals keep priority until an extra entry is armed."""
from dataclasses import replace
import math
import statistics

from daily_experiment import forecast_orders
from daily_fit import OUT
from daily_frequency import extra_orders,merge,window
from daily_policy import EVENING_WEIGHT,TAKE
from engine import Costs
from exits import Exit,MARKETS
from market import utc
from regime_test import FIRST,LAST,SPLIT
from report import save_csv
from risk_replay import replay
from rotation_data import panel
from rotation_run import load
from strength_plan import generate

TARGETS=(0.,TAKE,.01,.015)


def metrics(days):
    gains=[x for x in days.values() if x>0]
    losses=[x for x in days.values() if x<0]
    return [len(gains),len(losses),math.prod(1+x for x in days.values())-1,
            statistics.mean(gains) if gains else 0.,statistics.mean(losses) if losses else 0.,
            min(days.values(),default=0.)]


def attribution(trades,market):
    """Keep simulated quantities and times fixed when removing costs."""
    c=Costs(slip=market.slip)
    buys=math.fsum(t[5] for t in trades)
    sales=math.fsum(t[6] for t in trades)
    gross_buys=buys/c.buy
    gross_sales=sales/c.sell
    fees=buys-buys/(1+c.fee)+sales/(1-c.fee)-sales
    gross=gross_sales-gross_buys
    net=sales-buys
    slip=gross-net-fees
    if not math.isclose(net,math.fsum(t[-1] for t in trades),abs_tol=1e-8):
        raise ValueError("Unreconciled trade costs")
    # Equal percentage haircut per side for the same fills, before fees and slippage.
    limit=gross/(gross_buys+gross_sales) if gross_buys else None
    return [sum(t[3]>0 for t in trades),gross_buys,gross,fees,slip,net,limit]


def run():
    a=panel()
    base,trend=generate(a)["main","both"]
    bars=load({"base":(base,trend)},a,False)
    forecast=list(forecast_orders(a))
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(a,"laggard")]
    learned=[replace(o,weight=EVENING_WEIGHT) for o,_ in forecast]
    cases={"evening":merge(base,evening),"learned":merge(base,learned)}
    unique={(o.pair,o.time):o for plan in (learned,evening) for o in plan}
    for key,o in sorted(unique.items(),key=lambda x:x[0][1]):
        bars[key]=window(o,a)
    print("Validated",len(unique),"distinct daily windows",flush=True)
    rows,daily,annual,costs=[],[],[],[]
    for name,(orders,added) in cases.items():
        book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
        extra_days={utc(t)[:10] for t in added}
        for target in TARGETS:
            overrides={**trend,**{t:Exit("extra",lead=30,target=target) for t in added}}
            for market in MARKETS[:2]:
                for label,start in (("full",FIRST),("recent",SPLIT)):
                    stats,days,_,trades=replay(book,overrides,"stopped",market,start,LAST,
                                               reversal=Exit("time",lead=30))
                    extra={d:v for d,v in days.items() if d in extra_days}
                    for y in [label,*(range(2022,2027) if label=="full" else ())]:
                        subset=[t for t in trades if t[1][:10] in extra_days
                                and (y==label or t[1].startswith(str(y)))]
                        costs.append([name,target,market.label,y,*attribution(subset,market)])
                    active=len({r[1][:10] for r in trades if r[3]>0})
                    if not math.isclose(stats[2],metrics(days)[2],abs_tol=1e-10):
                        raise ValueError("Invalid daily ledger")
                    rows.append([name,target,market.label,label,active,*metrics(days),stats[3],stats[4],
                                 stats[6],*metrics(extra),sum(r[7]=="target" for r in trades)])
                    if label=="full":
                        daily.extend([name,target,market.label,d,int(d in extra_days),v] for d,v in days.items())
                        for y in range(2022,2027):
                            annual.append([name,target,market.label,y,*metrics({d:x for d,x in days.items()
                                                                            if d.startswith(str(y))})])
                        print(name,target,market.label,active,metrics(days)[0],
                              *(f"{v:+.2%}" for v in (stats[3],stats[4],metrics(extra)[2])),flush=True)
    save_csv(OUT/"targets.csv","rule target market period active wins losses net mean_win mean_loss worst cagr dd "
             "unfinished extra_wins extra_losses extra_net extra_mean_win extra_mean_loss extra_worst takes",rows)
    save_csv(OUT/"target_daily.csv","rule target market day extra net",daily)
    save_csv(OUT/"target_years.csv","rule target market year wins losses net mean_win mean_loss worst",annual)
    save_csv(OUT/"extra_costs.csv","rule target market period filled bought_usdt gross_usdt "
             "fees_usdt slippage_usdt net_usdt break_even_per_side",costs)


if __name__=="__main__":
    run()
