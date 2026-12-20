"""Explain risk differences by replaying the same signals under two counterfactuals."""
import math
from entry_learn_replay import PathRisk,plans
from entry_learn import OUT,START
from daily_switch import evaluate
from exit_learning_audit import read
from exits import MARKETS
from market import stamp
from prior_size import sizing
from report import save_csv
from rotation_data import panel
from rotation_run import load
from spot_archive import DAY
from strength_plan import generate

EVENT=stamp("2024-11-24")


def substitute(reference,plan):
    """Revert only the identified event day. This is diagnostic, never a forecast."""
    earlier=[g for g in plan if g[0][0]//DAY!=EVENT//DAY]
    original=[g for g in reference if g[0][0]//DAY==EVENT//DAY]
    if len(earlier)!=len(plan)-1 or len(original)!=1:
        raise ValueError("Missing event")
    return sorted(earlier+original,key=lambda g:g[0][0])


def run():
    data=panel()
    base,trend=generate(data)["main","both"]
    bars=load({"base":(base,trend)},data,False)
    schedules=plans(data,base,bars)
    reference=schedules["evening"]
    checks={(r["market"],r["rule"]):r for r in read(OUT/"summary.csv") if r["period"]=="test"}
    rows=[]
    for market in MARKETS[:2]:
        for key in ("evening","adaptive","guard"):
            chosen=schedules[key]
            for name in ("shared","separate","replace_day"):
                if key=="evening" and name=="replace_day":
                    continue
                plan=substitute(reference,chosen) if name=="replace_day" else chosen
                path=PathRisk()
                stats,log=evaluate(plan,trend,bars,market,START,separate=name=="separate",
                                   size_rule=sizing("half_evening",set()),
                                   extra_executor=path.execute,base_executor=path.execute)
                if stats[9] or stats[10]:
                    raise ValueError("Missed primary or unsettled trade")
                if name=="shared":
                    ref=checks[market.label,key]
                    if not all(math.isclose(float(ref[k]),stats[j],abs_tol=1e-9)
                               for k,j in (("dd",5),("net",3),("wins",1))):
                        raise ValueError("Baseline risk changed")
                xrp=[sum(r[5] for r in log if r[0]==d and not r[1] and r[2]=="XRPUSDT")
                     for d in ("2024-11-24","2024-11-25")]
                rows.append([market.label,key,name,*stats[:2],stats[4],*path.stats(stats),*xrp])
                print(market.label,key,name,stats[1],f"{stats[4]:.3%}",f"{stats[5]:.3%}",
                      f"{rows[-1][-3]:.3%}",*[round(v,1) for v in xrp],flush=True)
    save_csv(OUT/"diagnostic.csv","market rule scenario active wins cagr dd peak_utc trough_utc peak_usdt "
             "trough_usdt daily_dd xrp_24 xrp_25",rows)


if __name__=="__main__":
    run()
