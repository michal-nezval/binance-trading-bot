"""Replay frozen intraday decisions with market impact, primary priority and realised sizing."""
import csv
import math
from dataclasses import replace

from btc_lead_delay import calendar
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import schedule,evaluate
from entry_learn import OUT,REF,START,TIMES,SLOTS,RULES,results
from exit_sensitivity import resample,sensitivity
from exits import MARKETS,simulate
from engine import CAPITAL
from minute_spot import MINUTE
from market import STEP,stamp,utc
from prior_size import sizing
from regime_test import END,SPLIT,LAST
from report import save_csv
from rotation_data import panel
from rotation_run import load
from spot_archive import DAY,months
from strength_plan import generate


def plans(data,base,bars):
    choices={k:[] for k in RULES}
    needed={}
    with (OUT/"choices.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            slot=SLOTS[TIMES.index(r["scheduled_utc"])]
            when=stamp(r["day"])+(slot+1)*STEP
            if not START<=when<LAST or utc(when-STEP)!=r["decision_utc"]:
                raise ValueError("Invalid training range or time")
            choices[r["rule"]].append(when)
            needed[when]=r["pair"]
    lookup={}
    for slot in SLOTS:
        for o in extra_orders(data,"laggard",slot=slot):
            if o.time not in needed:
                continue
            if o.pair!=needed[o.time]:
                raise ValueError("Laggard changed")
            lookup[o.time]=replace(o,weight=EVENING_WEIGHT)
    for t,o in sorted(lookup.items()):
        if t not in base:
            bars[o.pair,t]=window(o,data)[:241].copy()
    outcomes=results()
    output={}
    for key,times in choices.items():
        if len(set(t//DAY for t in times))!=len(times):
            raise ValueError("More than one time selected")
        # A failed capacity check consumes the daily choice without a replacement.
        plan=list(schedule(base,[lookup[t] for t in times if t in lookup],True))
        if {t for g in plan for t,b,p in g if not p}!=set(base):
            raise ValueError("Missed primary")
        actual={t for g in plan for t,b,p in g if p}
        expected={t for t in times if ("normal",t//DAY*DAY,SLOTS.index(t%DAY//STEP-1)) in outcomes}
        if actual!=expected:
            raise ValueError("Unexpected availability")
        output[key]=plan
    return output


class PathRisk:
    """Track when the maximum drawdown occurred and measure it separately at daily closes."""
    def __init__(self):
        self.peak=CAPITAL
        self.peak_time=START
        self.worst=(0.,START,START,CAPITAL,CAPITAL)
        self.daily={}

    def execute(self,groups,policy,market,*,record,**kwargs):
        def watch(t,curve):
            record(t,curve)
            for i,v in enumerate(curve):
                if v>self.peak:
                    self.peak,self.peak_time=v,t+i*MINUTE
                drawdown=1-v/self.peak
                if drawdown>self.worst[0]:
                    self.worst=drawdown,self.peak_time,t+i*MINUTE,self.peak,v
            self.daily[t//DAY]=curve[-1]
        return simulate(groups,policy,market,record=watch,**kwargs)

    def stats(self,result):
        if not math.isclose(self.worst[0],result[5],abs_tol=1e-10):
            raise ValueError("Intraday risk mismatch")
        peak=CAPITAL
        worst=0.
        for value in self.daily.values():
            peak=max(peak,value)
            worst=max(worst,1-value/peak)
        dd,top,bottom,high,low=self.worst
        return [dd,utc(top),utc(bottom),high,low,worst]


def run():
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    schedules=plans(data,base,bars)
    with (REF/"summary.csv").open(encoding="utf-8") as file:
        checks={r["market"]:r for r in csv.DictReader(file)
                if r["scheduled_utc"]=="19:45" and r["period"]=="recent"}
    idx=resample(len(list(months("2023-01",END))))
    rows,trades,changes,risks=[],[],[],[]
    for market in MARKETS[:2]:
        for label,left in (("test",START),("recent",SPLIT)):
            history={}
            for key,plan in schedules.items():
                parts=history[key]=[]
                path=PathRisk()
                result,log=evaluate(plan,trend,bars,market,left,parts=parts,size_rule=sizing("half_evening",set()),
                                    extra_executor=path.execute,base_executor=path.execute)
                if result[9] or result[10]:
                    raise ValueError("Missed primary or unsettled trade")
                if key=="evening" and label=="recent":
                    for j,k in enumerate("active wins losses net cagr dd extra_net".split()):
                        if not math.isclose(result[j],float(checks[market.label][k]),abs_tol=1e-9):
                            raise ValueError("Reference mismatch "+k)
                extra=[v for _,k,v,n in parts if k=="extra" and n]
                ids=market.label,label,key
                risks.append([*ids,*path.stats(result)])
                rows.append([*ids,*result[:7],len(extra),sum(v>0 for v in extra),result[8]])
                print(*ids,*result[:2],*(f"{v:+.3%}" for v in result[4:7]),flush=True)
                if label!="test":
                    continue
                trades.extend([market.label,key,*r] for r in log)
                a,b=calendar(history["evening"]),calendar(parts)
                dates=sorted(a.keys()|b.keys())
                changes.append([market.label,key,*sensitivity(
                    {d:a.get(d,0.) for d in dates},{d:b.get(d,0.) for d in dates},idx,
                    start="2023-01",end=END,days=(LAST-START)//DAY)])
    save_csv(OUT/"summary.csv","market period rule active wins losses net cagr dd extra_net buys extra_wins switches",rows)
    save_csv(OUT/"risk.csv","market period rule dd peak_utc trough_utc peak_usdt trough_usdt daily_dd",risks)
    save_csv(OUT/"ledger.csv","market rule day extra pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"sensitivity.csv","market rule delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",changes)


if __name__=="__main__":
    run()
