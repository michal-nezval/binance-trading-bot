"""Move the ordinary laggard signal through the day. Keep original trades and cash limits."""
from dataclasses import replace
import csv
import math

from btc_lead_delay import calendar
from daily_frequency import extra_orders,window
from daily_policy import SLOTS,EVENING_WEIGHT
from daily_shock import quarantined
from daily_switch import schedule,evaluate
from evening_time import OUT as REF
from exit_sensitivity import resample,sensitivity
from exits import MARKETS,fill
from market import STEP,utc
from prior_size import sizing
from regime_test import START,END,FIRST,SPLIT
from report import save_csv
from rotation_data import panel
from rotation_run import load
from spot_archive import DAY,months
from strength_plan import generate

OUT=REF.parent/"entry-clock"


def build(data,base,original,slot,blocked):
    bars=dict(original)
    orders=[]
    for o in extra_orders(data,"laggard",slot=slot):
        if o.time//DAY*DAY in blocked:
            continue
        if o.time%DAY!=(slot+1)*STEP:
            raise ValueError("Changed trade time")
        orders.append(replace(o,weight=EVENING_WEIGHT))
        # A tie is decided in favour of the primary order with its original price series.
        if o.time not in base:
            bars[o.pair,o.time]=window(o,data)[:241].copy()
    plan=list(schedule(base,orders,True))
    if {t for group in plan for t,b,p in group if not p}!=set(base):
        raise ValueError("Lost primary decision")
    return plan,bars


def matched(plan,bars,market,hour):
    for group in plan:
        for t,batch,policy in group:
            if not policy:
                continue
            o,=batch
            _,(_,paid,_,sold,_,reason,left)=fill(bars[o.pair,t],125.,o.capacity,policy,market)
            if left:
                raise ValueError("Unsettled isolated position")
            yield [market.label,hour,utc(t)[:10],o.pair,paid,sold,reason,sold-paid]


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    data=panel()
    base,trend=generate(data)["main","both"]
    original=load({"base":(base,trend)},data,False)
    blocked=quarantined()
    with (REF/"matched.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["day"]):r for r in csv.DictReader(file) if r["rule"]=="original"}
    idx=resample(len(list(months(START,END))))
    history={}
    rows,trades,changes,isolated=[],[],[],[]
    for slot in (78,*(s for s in SLOTS if s!=78)):
        plan,bars=build(data,base,original,slot,blocked)
        hour=utc(FIRST+(slot+1)*STEP)[11:]
        for market in MARKETS[:2]:
            pairs=list(matched(plan,bars,market,hour))
            if slot==78:
                for r in pairs:
                    ref=refs[market.label,r[2]]
                    if r[3]!=ref["pair"] or not math.isclose(r[-1],float(ref["net"]),abs_tol=1e-8):
                        raise ValueError("Altered reference trade")
            isolated.extend(pairs)
            for label,left in (("full",FIRST),("recent",SPLIT)):
                parts=[]
                result,log=evaluate(plan,trend,bars,market,left,parts=parts,size_rule=sizing("half_evening",set()))
                if result[9] or result[10]:
                    raise ValueError("Missed primary or unsettled trade")
                if slot==78:
                    history[market.label,label]=calendar(parts)
                if label=="full":
                    a,b=history[market.label,label],calendar(parts)
                    dates=sorted(a.keys()|b.keys())
                    changes.append([market.label,hour,*sensitivity(
                        {d:a.get(d,0.) for d in dates},{d:b.get(d,0.) for d in dates},idx)])
                    trades.extend([market.label,hour,*r] for r in log)
                fixed=[r[-1] for r in pairs if r[2]>=utc(left)[:10] and r[4]>0]
                rows.append([market.label,label,hour,*result[:7],len(fixed),sum(x>0 for x in fixed),
                             math.fsum(fixed),result[8]])
                print(market.label,label,hour,*result[:2],f"{result[4]:.3%}",f"{result[6]:.3%}",
                      len(fixed),round(math.fsum(fixed),2),flush=True)
    save_csv(OUT/"summary.csv","market period scheduled_utc active wins losses net cagr dd extra_net buys "
             "fixed_wins fixed_net switches",rows)
    save_csv(OUT/"ledger.csv","market scheduled_utc day extra pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"matched.csv","market scheduled_utc day pair paid sold reason net",isolated)
    save_csv(OUT/"sensitivity.csv","market scheduled_utc delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",changes)


if __name__=="__main__":
    run()
