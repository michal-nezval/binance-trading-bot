"""Incremental value of using a high relative premium before the ordinary evening selection."""
import csv
import math
from dataclasses import replace

from daily_fit import OUT as DAILY
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT,EVENING
from daily_switch import schedule,evaluate
from exits import Exit,MARKETS
from market import STEP
from premium_signal import OUT,plans,premium_panel
from regime_test import FIRST,SPLIT
from report import save_csv
from rotation_data import panel
from rotation_run import load
from spot_archive import DAY
from strength_plan import generate


def combine(base,evening,signals,policy=Exit("premium",lead=30)):
    eligible=[o for o in signals if o.time%DAY<=EVENING+STEP]
    rules={o.time:policy for o in eligible}
    return list(schedule(base,eligible+evening,True,policies=rules))


def paired(before,after):
    def returns(parts):
        days={}
        for day,_,gain,_ in parts:
            days[day]=days.get(day,1.)*(1+gain)
        return days
    a,b=returns(before),returns(after)
    ratios=sorted(b.get(d,1.)/a.get(d,1.) for d in a.keys()|b.keys())
    return math.prod(ratios)-1,math.prod(ratios[:-3])-1


def run():
    data=panel()
    premiums=premium_panel()
    scaled=plans(data,premiums,scaled=True)
    signals={"original":[],"fixed20":plans(data,premiums)["premium",20],
             **{f"scaled{n}":scaled["premium",n] for n in (2,3,5)}}
    compare(data,signals,OUT,Exit("premium",lead=30))


def compare(data,signals,folder,policy):
    """Keep the original daily account, costs and execution identical across signal tests."""
    if not signals or next(iter(signals))!="original" or len(signals["original"]) or policy.name in ("base","extra"):
        raise ValueError("Expected unmodified reference as first schedule and distinct signal name")
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    schedules={name:combine(base,evening,orders,policy) for name,orders in signals.items()}
    needed={(o.pair,t):o for plan in schedules.values() for groups in plan for t,batch,rule in groups
            if rule is not None for o in batch}
    for pair,t in sorted(needed,key=lambda k:k[1]):
        bars[pair,t]=window(needed[pair,t],data)[:policy.hold+31].copy()
    print("Verified",len(needed),"additional minute windows",flush=True)
    with (DAILY/"switch.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["switch"]=="1"}
    rows,log,before,trades=[],[],{},[]
    for name,plan in schedules.items():
        for mode in MARKETS[:2]:
            for label,start in (("full",FIRST),("recent",SPLIT)):
                parts=[]
                result,ledger=evaluate(plan,trend,bars,mode,start,parts=parts)
                key=mode.label,label
                if name=="original":
                    before[key]=parts
                    for j,k in enumerate(("active","wins","losses","net","cagr","dd","extra_net")):
                        if not math.isclose(result[j],float(ref[key][k]),abs_tol=1e-10):
                            raise ValueError("Reference mismatch: "+k)
                values=[v for _,kind,v,count in parts if kind==policy.name and count]
                gain=math.prod(1+x for x in values)-1
                delta,ex3=paired(before[key],parts)
                if not math.isclose(1+delta,(1+result[3])/(1+float(ref[key]["net"])),abs_tol=1e-10):
                    raise ValueError("Inconsistent paired comparison")
                rows.append([name,*key,*result[:7],len(values),sum(x>0 for x in values),
                             gain,delta,ex3,result[9],result[10]])
                if label=="full":
                    log.extend([name,mode.label,*r] for r in parts)
                    extra_kind={day:kind for day,kind,_,_ in parts if kind!="base"}
                    for day,is_extra,*trade in ledger:
                        kind=extra_kind[day] if is_extra else "base"
                        trades.append([name,mode.label,day,kind,*trade])
                print(name,*key,result[0],result[1],len(values),
                      *(f"{v:+.3%}" for v in (result[4],gain,delta,ex3)),flush=True)
    save_csv(folder/"combined.csv","rule market period active wins losses net cagr dd extra_net "
             f"{policy.name}_days {policy.name}_wins {policy.name}_net relative relative_ex3 missed unfinished",rows)
    save_csv(folder/"parts.csv","rule market day kind net filled",log)
    save_csv(folder/"combined_trades.csv","rule market day kind pair entry_utc last_sale_utc paid "
             "reason residual pnl",trades)


if __name__=="__main__":
    run()
