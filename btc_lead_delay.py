"""Vary only the execution delay on BTC selloffs, with other orders held to the same rules."""
import csv
import math
from dataclasses import replace

from btc_lead_account import combine,load_impulses,OUT
from daily_frequency import extra_orders,window
from daily_policy import EVENING_WEIGHT
from daily_switch import evaluate
from exit_sensitivity import resample,sensitivity
from exits import MARKETS,START,END,simulate
from premium_combined import paired
from regime_test import FIRST,SPLIT
from report import save_csv
from rotation_data import panel
from rotation_run import load
from spot_archive import months
from strength_plan import generate

ROOT=OUT/"fall"


def delayed(delay):
    def execute(groups,policy,mode,**kw):
        if policy.name=="impulse":
            mode=replace(mode,delay=delay)
        return simulate(groups,policy,mode,**kw)
    return execute


def calendar(parts):
    days={}
    for day,_,gain,_ in parts:
        days[day]=(1+days.get(day,0.))*(1+gain)-1
    return days


def run():
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    evening=[replace(o,weight=EVENING_WEIGHT) for o in extra_orders(data,"laggard")]
    for o in evening:
        bars[o.pair,o.time]=window(o,data)
    signals=load_impulses(bars,ROOT,True)
    with (ROOT/"combined.csv").open(encoding="utf-8") as file:
        refs={(r["market"],r["period"],r["rule"]):r for r in csv.DictReader(file)}
    idx=resample(len(list(months(START,END))))
    rows,blocks,years=[],[],[]
    for mode in MARKETS[:2]:
        for label,left in (("full",FIRST),("recent",SPLIT)):
            ref=refs[mode.label,label,"original"]
            original=combine(base,evening,[],1)
            before=[]
            baseline,_=evaluate(original,trend,bars,mode,left,parts=before)
            if not math.isclose(baseline[3],float(ref["net"]),abs_tol=1e-10):
                raise ValueError("Reference mismatch")
            for name in ("weakest","oversold"):
                for delay in (1,2,3,5):
                    plan=combine(base,evening,signals[name],delay)
                    parts=[]
                    result,_=evaluate(plan,trend,bars,mode,left,parts=parts,extra_executor=delayed(delay))
                    if delay==1 and not math.isclose(result[3],float(refs[mode.label,label,name]["net"]),abs_tol=1e-10):
                        raise ValueError("Reference impulse mismatch")
                    inc,ex3=paired(before,parts)
                    returns=[value for _,kind,value,filled in parts if kind=="impulse" and filled]
                    standalone=math.prod(1+x for x in returns)-1
                    rows.append([mode.label,label,name,delay,*result[:6],len(returns),standalone,
                                 inc,ex3,result[9],result[10]])
                    print(mode.label,label,name,delay,len(returns),
                          *(f"{v:+.3%}" for v in (result[4],standalone,inc,ex3)),flush=True)
                    if label=="full":
                        a,b=calendar(before),calendar(parts)
                        dates=sorted(a.keys()|b.keys())
                        a,b=({d:table.get(d,0.) for d in dates} for table in (a,b))
                        effect=sensitivity(a,b,idx)
                        if not math.isclose(effect[0],result[4]-baseline[4],abs_tol=1e-9):
                            raise ValueError("Inconsistent daily series")
                        blocks.append([mode.label,name,delay,*effect])
                        for y in range(2022,2027):
                            ra,rb=(math.prod(1+v for d,v in s.items() if d.startswith(str(y)))-1 for s in (a,b))
                            years.append([mode.label,name,delay,y,ra,rb,rb-ra])
    save_csv(ROOT/"delay.csv","market period rule delay active wins losses net cagr dd impulses "
             "impulse_net relative relative_ex3 missed unfinished",rows)
    save_csv(ROOT/"sensitivity.csv","market rule delay difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",blocks)
    save_csv(ROOT/"years.csv","market rule delay year original candidate difference",years)


if __name__=="__main__":
    run()
