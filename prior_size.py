"""Explore whether the effect comes from the previous drawdown or increasing all primary positions."""
from collections import defaultdict
import csv
import math

from daily_switch import evaluate
from exits import MARKETS
from market import utc
from premium_combined import paired
from prior_drop import cases,references,OUT
from report import save_csv
from spot_archive import DAY

RULES=("original","trim_evening","half_evening","trim_primary","raise_all","raise_flag","selective")


def sizing(rule,flags):
    if rule not in RULES:
        raise ValueError("Unknown sizing rule")
    def adjust(o,extra,n):
        flagged=(o.time//DAY,o.pair) in flags
        if (extra and rule=="half_evening") or (flagged and ((extra and rule in ("trim_evening","selective")) or
                       (not extra and rule=="trim_primary"))):
            return o.weight*.5
        if not extra and (rule=="raise_all" or (flagged and rule in ("raise_flag","selective"))):
            return max(o.weight,min(o.weight*1.5,.35,.60/n))
        return o.weight
    return adjust


def run():
    ref=references()
    rows,trades,years=[],[],[]
    for label,left,right,plan,trend,bars,risks in cases():
        flags={k for k,x in risks.items() if x is not None and x>=.08-1e-12}
        for mode in MARKETS[:2]:
            history={}
            for rule in RULES:
                parts=history[rule]=[]
                stats,log=evaluate(plan,trend,bars,mode,left,right=right,parts=parts,size_rule=sizing(rule,flags))
                if rule=="original" and not math.isclose(stats[3],ref[label,mode.label],abs_tol=1e-9):
                    raise ValueError("Baseline mismatch")
                if stats[9] or stats[10]:
                    raise ValueError("Blocked trade or unfinished position")
                delta,robust=paired(history["original"],parts)
                versus,ex3=paired(history["raise_all"],parts) if rule in ("raise_flag","selective") else (None,None)
                by_day=defaultdict(list)
                for d,k,v,n in parts:
                    by_day[d].append(v)
                gross_exposure=math.fsum(r[5] for r in log)
                rows.append([label,mode.label,rule,*stats[:7],gross_exposure,delta,robust,versus,ex3])
                if label!="recent":
                    trades.extend([label,mode.label,rule,*r] for r in log)
                    for year in sorted({d[:4] for d in by_day}):
                        net=math.prod(1+x for d,values in by_day.items() if d.startswith(year) for x in values)-1
                        years.append([label,mode.label,rule,year,net])
                print(label,mode.label,rule,stats[1],*(f"{v:+.3%}" for v in
                      (stats[4 if label in ("full","recent") else 3],stats[5],delta,robust)),flush=True)
    save_csv(OUT/"size.csv","period market rule active wins losses net cagr dd evening_net turnover "
             "relative ex3 vs_larger vs_larger_ex3",rows)
    save_csv(OUT/"size_trades.csv","period market rule day extra pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"size_years.csv","period market rule year net",years)


if __name__=="__main__":
    run()
