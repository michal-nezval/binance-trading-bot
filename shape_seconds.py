"""Use the same observed seconds for the weekly allocation and the confirmation tilt."""
import csv
import math

from exits import MARKETS
from market import utc
from report import save_csv
from second_replay import OUT as REFERENCE, DAY, Trial, prepare, simulate
from shape_minute import OUT, combine
from shape_tilt import measurements
from trend_shape import select


def favor(book,trend):
    data=measurements("main",book,trend)
    trial=[]
    for t,batch in book:
        if t not in trend or t not in data:
            trial.append((t,batch))
            continue
        recent=select(data[t],"recent")
        base=[(o,(b,x)) for o,b,x in batch]
        shared=[item for item in base if item[0].pair[:-4] in recent]
        new=combine(base,shared,"favor")
        trial.append((t,[(o,b,x) for o,(b,x) in new]))
    with (OUT/"main"/"focus"/"trades.csv").open(encoding="utf-8") as file:
        expected={(r["planned_utc"],r["pair"]):float(r["weight"]) for r in csv.DictReader(file)
                  if r["rule"]=="favor"}
    if {(utc(t),o.pair):o.weight for t,g in trial for o,*_ in g}!=expected:
        raise ValueError("Mismatch between minute and second plans")
    return trial


def run():
    book,trend,periods=prepare()
    trial=favor(book,trend)
    with (REFERENCE/"concentration.csv").open(encoding="utf-8") as file:
        ref={(r["market"],r["volume"],r["period"]):r for r in csv.DictReader(file)}
    rows=[]
    for market in MARKETS[:2]:
        for directional in (False,True):
            mode="side" if directional else "total"
            for rule,plan in (("rsi",book),("weekly",book),("favor",trial)):
                for period,left,right in periods:
                    subset=[g for g in plan if left<=g[0]<right]
                    stats,_,_=simulate(subset,trend,Trial(10,60,directional),market,cooldown=rule!="rsi")
                    cagr=(1+stats[1])**(365.2425*DAY/(right-left))-1
                    if rule=="rsi":
                        expected=ref[market.label,mode,period]
                        if not math.isclose(cagr,float(expected["cagr"]),abs_tol=1e-10):
                            raise ValueError("Reference CAGR mismatch")
                    rows.append([rule,market.label,mode,period,*stats,cagr])
                    if period=="full":
                        print(rule,market.label,mode,f"{cagr:+.2%} DD {stats[2]:.2%}",stats[4],flush=True)
    save_csv(OUT/"main"/"focus"/"seconds.csv",
             "rule market volume period trades net dd ex3 unfinished filled cagr",rows)


if __name__=="__main__":
    run()
