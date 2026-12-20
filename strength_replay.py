"""Use matched, volume-limited minute executions to assess BTC regime rules."""
import argparse
import csv
import math

from breadth import PERIODS
from exits import MARKETS, Exit
from market import stamp,utc
from regime_test import FIRST,LAST
from report import save_csv
from risk_replay import FIELDS,replay
from rotation_data import panel
from rotation_run import load
from rsi_split import compare
from staging_replay import OUT as REFERENCE
from strength_plan import generate,OUT,UNIVERSES,RULES


def simulate(orders,trend,bars,market,period):
    _,left,right=period
    book=[(t,[(o,bars[o.pair,t]) for o in group]) for t,group in orders.items()]
    if period[0]=="skip_nov24":
        book=[g for g in book if not stamp("2024-11-01")<=g[0]<stamp("2024-12-01")]
    return replay(book,trend,"stopped",market,left,right,reversal=Exit("time",lead=30))


def evaluate(books,bars,universes=UNIVERSES,rules=RULES,folder=OUT):
    with (REFERENCE/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["basket"],r["market"],r["period"]):r for r in csv.DictReader(file)
              if r["mode"]=="early"}
    summary,ledger,paired,annual=[],[],[],[]
    periods=(*PERIODS,("skip_nov24",FIRST,LAST))
    for u in universes:
        daily={}
        for rule in rules:
            orders,trend=books[u,rule]
            for market in MARKETS:
                for period in periods:
                    label=period[0]
                    if market.label=="late" and label!="full":
                        continue
                    stats,days,decisions,trades=simulate(orders,trend,bars,market,period)
                    if rule=="fixed" and label!="skip_nov24":
                        ref=refs["main" if u=="main" else "fixed_reversal",market.label,label]
                        if any(not math.isclose(x,float(ref[k]),abs_tol=1e-10)
                               for k,x in zip(FIELDS.split(),stats,strict=True)):
                            raise ValueError(f"{u} {label}: reference account changed")
                    summary.append([u,rule,market.label,label,*stats])
                    if label=="full":
                        daily["available" if rule=="fixed" else rule,market.label]=days
                        ledger.extend([u,rule,market.label,*d,*r[1:]]
                                      for d,r in zip(decisions,trades,strict=True))
                        for y in range(2022,2027):
                            net=math.prod(1+x for d,x in days.items() if d.startswith(str(y)))-1
                            annual.append([u,rule,market.label,y,net])
                        if not math.isclose(math.prod(1+x[-1] for x in annual[-5:])-1,stats[2],abs_tol=1e-9):
                            raise ValueError("Yearly results disagree")
                        print(u,rule,market.label,stats[0],*(f"{v:+.2%}" for v in stats[3:5]),
                              stats[6],"unfinished",flush=True)
        paired.extend([u,*r] for r in compare(PERIODS,daily,rules[1:]))
    folder.mkdir(exist_ok=True,parents=True)
    save_csv(folder/"summary.csv","basket rule market period "+FIELDS,summary)
    save_csv(folder/"years.csv","basket rule market year net",annual)
    save_csv(folder/"paired.csv","basket rule market difference p05 p95 difference_ex3 cagr_p05 cagr_p95 removed_days",paired)
    save_csv(folder/"trades.csv","basket rule market planned_utc pair trend weight after_stop entry_utc "
             "last_minute_utc qty buy_vwap basis proceeds reason residual pnl",ledger)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--download",action="store_true")
    data=panel()
    plans=generate(data)
    evaluate(plans,load(plans,data,parser.parse_args().download))
