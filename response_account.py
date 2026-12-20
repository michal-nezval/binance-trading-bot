"""Replay BTC response entries instead of the daily fallback, preserving primary priority."""
import csv
import math
from dataclasses import replace

from adaptive_target import OUT as TARGET
from btc_lead import execution_bars
from btc_lead_account import combine
from btc_lead_control import remove_impulse
from btc_lead_delay import calendar
from btc_response import OUT
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT,TAKE
from daily_switch import evaluate
from exit_sensitivity import resample,sensitivity
from exits import MARKETS,Order
from market import stamp
from minute_spot import MINUTE
from prior_size import sizing
from regime_minute import month
from regime_test import START,END,FIRST,LAST,SPLIT
from report import save_csv
from response_check import selected,validate
from rotation_data import panel
from rotation_run import load
from spot_archive import months
from strength_plan import generate


def orders(signals,bars):
    pool={}
    for r in signals:
        t=int(r["t"])
        if t<FIRST:
            continue
        m=r["decision_utc"][:7]
        offset=(t-stamp(m+"-01"))//MINUTE
        for field in ("asset","weakest"):
            asset=r[field]
            pair=asset+"USDT"
            series=execution_bars(month(asset,m),offset)
            bars.setdefault((pair,t),series)
            pool[t,field]=Order(pair,t,series[0,0],float(r[asset]),EVENING_WEIGHT)
    for key in ("up","down","first","weakest"):
        field="weakest" if key=="weakest" else "asset"
        yield key,[pool[int(r["t"]),field] for r in selected(signals,"first" if key=="weakest" else key)
                   if int(r["t"])>=FIRST]


def take_profit(plan):
    return [[(t,batch,replace(p,target=TAKE) if p and p.name=="impulse" else p)
             for t,batch,p in group] for group in plan]


def compare(original,parts,idx):
    a,b=calendar(original),calendar(parts)
    keys=sorted(a.keys()|b.keys())
    return sensitivity(*({d:table.get(d,0.) for d in keys} for table in (a,b)),idx)


def run():
    signals,_=validate()
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    plans={key:combine(base,evening,entries,1)
           for key,entries in [("original",[]),*orders(signals,bars)]}
    for name in ("up","down","first"):
        plans[name+"_cash"]=list(remove_impulse(plans[name]))
    plans["up_take"]=take_profit(plans["up"])
    with (TARGET/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["rule"]=="60"}
    idx=resample(len(list(months(START,END))))
    summaries,stress,trades=[],[],[]
    for mode in MARKETS[:2]:
        for label,left in (("full",FIRST),("recent",SPLIT)):
            history={}
            for name,plan in plans.items():
                parts=history[name]=[]
                stats,log=evaluate(plan,trend,bars,mode,left,right=LAST,parts=parts,
                                   size_rule=sizing("half_evening",set()))
                if stats[9] or stats[10] or stats[7]!=sum(left<=t<LAST for t in base):
                    raise ValueError("Unsettled position or missing primary")
                if name=="original":
                    ref=refs[mode.label,label]
                    for j,k in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(stats[j],float(ref[k]),abs_tol=1e-9):
                            raise ValueError("Reference mismatch "+k)
                paid={d:v for d,kind,v,n in parts if kind=="impulse" and n}
                attempted={d for d,kind,v,n in parts if kind=="impulse"}
                gain=math.prod(1+x for x in paid.values())-1
                summaries.append([mode.label,label,name,*stats[:7],len(paid),sum(v>0 for v in paid.values()),gain])
                if label=="full":
                    trades.extend([mode.label,name,"main" if not r[1] else "impulse" if r[0] in attempted else "evening",
                                   r[0],*r[2:]] for r in log)
                print(mode.label,label,name,stats[:2],len(paid),
                      *(f"{v:+.3%}" for v in (gain,stats[4],stats[5])),flush=True)
            if label=="full":
                for name,parts in history.items():
                    if name=="original" or name.endswith("_cash"):
                        continue
                    for control in ("original",{"weakest":"first","up_take":"up"}.get(name,name)+"_cash"):
                        stress.append([mode.label,name,control,*compare(history[control],parts,idx)])
    save_csv(OUT/"summary.csv","market period rule active wins losses net cagr dd extra_net impulses "
             "impulse_wins impulse_net",summaries)
    save_csv(OUT/"stress.csv","market rule control delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",stress)
    save_csv(OUT/"ledger.csv","market rule kind day pair entry_utc last_sale_utc paid reason residual pnl",trades)


if __name__=="__main__":
    run()
