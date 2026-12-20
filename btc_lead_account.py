"""Causal switch between a minute-level BTC impulse, evening choice and scheduled primary signal."""
import csv
import math
from dataclasses import replace

from btc_lead import OUT,execution_bars
from daily_fit import OUT as DAILY
from daily_frequency import extra_orders,window
from daily_policy import EVENING,EVENING_WEIGHT
from daily_switch import schedule,evaluate
from exits import MARKETS,Exit,Order
from market import STEP,stamp,utc
from minute_spot import MINUTE
from premium_combined import paired
from regime_minute import month
from regime_test import FIRST,SPLIT
from report import save_csv
from rotation_data import panel
from rotation_run import load
from spot_archive import DAY
from strength_plan import generate


def combine(base,evening,impulses,delay):
    primary={t//DAY:t for t in base}
    result={g[0][0]//DAY:g for g in schedule(base,evening,True)}
    seen=set()
    for o in impulses:
        d=o.time//DAY
        if d in seen or o.time%DAY>EVENING or o.time%MINUTE:
            raise ValueError("Invalid BTC decision time")
        seen.add(d)
        planned=primary.get(d)
        policy=Exit("impulse",hold=210+delay)
        if planned is None:
            result[d]=[(o.time,[o],policy)]
            continue
        boundary=planned-STEP
        if boundary<=o.time+delay*MINUTE:
            # The primary alert is known by the actual buy minute.
            result[d]=[(planned,base[planned],None)]
            continue
        signal=(boundary-o.time)//MINUTE
        result[d]=[(o.time,[o],replace(policy,switch_signal=signal)),(planned,base[planned],None)]
    return [result[d] for d in sorted(result)]


def load_impulses(bars,folder=OUT,fall=False):
    signals=({"original":[],"weakest":[],"strongest":[],"resilient":[],"oversold":[]} if fall
             else {"original":[],"weakest":[],"lagging":[],"break":[],"rebound":[]})
    events=[]
    with (folder/"signals.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            if (r["rule"]!="flow" or float(r["threshold"])!=.01
                    or not (r["rank"]=="1" or (fall and r["rank"]=="4"))):
                continue
            time=r["decision_utc"]
            minute=int(time[11:13])*60+int(time[14:16])
            t=stamp(time[:10])+minute*MINUTE
            offset=(stamp(time[:10])-stamp(time[:7]+"-01"))//MINUTE
            btc=month("BTC",time[:7])[offset:offset+1440]
            asset=r["asset"]
            raw=month(asset,time[:7])[offset:offset+1440]
            series=execution_bars(raw,minute)
            order=Order(asset+"USDT",t,series[0][0],float(r["capacity"]),EVENING_WEIGHT)
            if (order.pair,t) not in bars:
                bars[order.pair,t]=series
            prior_high=float(btc[minute-65:minute-5,1].max())
            current=float(btc[minute-1,3])
            kind="weakest" if r["rank"]=="1" else "strongest"
            signals[kind].append(order)
            if fall:
                if kind=="strongest" and float(r["lag"])<0:
                    signals["resilient"].append(order)
                elif kind=="weakest" and float(r["lag"])>0:
                    signals["oversold"].append(order)
            else:
                kind="break" if current>prior_high else "rebound"
                signals[kind].append(order)
                if float(r["lag"])>0:
                    signals["lagging"].append(order)
            events.append([time,asset,r["lag"],current,prior_high,kind])
    save_csv(folder/"selection.csv","decision_utc asset lag btc_close prior_high category",events)
    return signals


def run(fall=False):
    folder=OUT/"fall" if fall else OUT
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    signals=load_impulses(bars,folder,fall)
    with (DAILY/"switch.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"]):r for r in csv.DictReader(file) if r["switch"]=="1"}
    rows,trades=[],[]
    for market in MARKETS[:2]:
        for period,start in (("full",FIRST),("recent",SPLIT)):
            ref=refs[market.label,period]
            for name,orders in signals.items():
                plan=combine(base,evening,orders,market.delay)
                parts=[]
                result,log=evaluate(plan,trend,bars,market,start,parts=parts)
                if name=="original":
                    before=parts
                    for j,k in enumerate(("active","wins","losses","net","cagr","dd","extra_net")):
                        if not math.isclose(result[j],float(ref[k]),abs_tol=1e-10):
                            raise ValueError("Account 14 mismatch: "+k)
                delta,robust=paired(before,parts)
                if not math.isclose((1+result[3])/(1+float(ref["net"])),1+delta,abs_tol=1e-10):
                    raise ValueError("Paired ledger mismatch")
                selected={d for d,kind,v,n in parts if kind=="impulse"}
                added={d:v for d,kind,v,n in parts if kind=="impulse" and n}
                gain=math.prod(1+x for x in added.values())-1
                rows.append([name,market.label,period,*result[:11],len(added),sum(v>0 for v in added.values()),
                             gain,delta,robust])
                if period=="full":
                    for d,extra,*r in log:
                        kind=("impulse" if d in selected else "evening") if extra else "base"
                        trades.append([name,market.label,d,kind,*r])
                print(name,market.label,period,result[0],result[1],len(added),
                      *(f"{v:+.3%}" for v in (result[4],gain,delta,robust)),result[9:11],flush=True)
    save_csv(folder/"combined.csv","rule market period active wins losses net cagr dd extra_net primary "
             "switches missed unfinished impulses profitable impulse_net relative relative_ex3",rows)
    save_csv(folder/"combined_trades.csv","rule market day kind pair entry_utc last_sale_utc paid reason residual pnl",trades)


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--fall",action="store_true")
    run(parser.parse_args().fall)
