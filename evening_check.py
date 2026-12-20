"""Freeze December choices before reading any execution prices. Audit paired returns."""
import argparse
import csv
import math
import numpy as np

from blind import reconcile
from btc_lead_delay import calendar
from daily_policy import SYMBOLS,EVENING,EVENING_WEIGHT
from daily_switch import evaluate,schedule
from december_check import prices,fetch,ROOT,WARM,BOUNDARY,END
from evening_rank import OUT,REF,RULES,FEATURES,choose,describe
from exit_sensitivity import resample,sensitivity
from exits import MARKETS,Order,decode
from market import STEP,utc
from minute_spot import MINUTE
from prior_size import sizing
from regime_test import START,END as STOP,LAST
from report import save_csv
from spot_archive import DAY,ASSETS,months


def read(name,root=OUT):
    with (root/(name+".csv")).open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def december(data):
    rows=[r for r in read("models") if r["cutoff_utc"]==utc(BOUNDARY)]
    if LAST!=BOUNDARY or [r["feature"] for r in rows]!=FEATURES:
        raise ValueError("Missing December model")
    model=(int(rows[0]["days"]),np.array([float(r["scale"]) for r in rows]),
           np.array([[float(r[key]) for key in RULES[1:]] for r in rows]))
    ids=[ASSETS.index(s) for s in SYMBOLS]
    for day in range(BOUNDARY,END,DAY):
        k=(day+EVENING-WARM)//STEP
        x,j=describe(data[:,ids,k-97:k])
        selected,_=choose(x,j,model)
        yield [day,k,*[SYMBOLS[i] for i in selected]]


def extension(download):
    data=prices(False)
    decisions=list(december(data))
    save_csv(OUT/"december_choices.csv","decision_utc "+" ".join(RULES),
             [[utc(day+EVENING),*symbols] for day,k,*symbols in decisions])
    bars,plans={},{r:[] for r in RULES}
    for day,k,*symbols in decisions:
        t=day+EVENING+STEP
        for rule,s in zip(RULES,symbols,strict=True):
            a=ASSETS.index(s)
            cap=min(.01*np.quantile(data[4,a,k-96:k],.25),.02*data[4,a,k]/15)
            if cap<10:
                continue
            o=Order(s+"USDT",t,data[0,a,k+1],cap,EVENING_WEIGHT)
            if (o.pair,t) not in bars:
                path=ROOT/f"{o.pair}-{t}.json"
                raw=fetch(path,o.pair,"1m",t,day+DAY-STEP+MINUTE,241,download)
                bars[o.pair,t]=decode(o,raw)
                reconcile(bars[o.pair,t],data[:,a,k+1:k+17])
            plans[rule].append(o)
    refs={r["market"]:r for r in read("size",REF) if r["period"]=="december" and r["rule"]=="half_evening"}
    rows,log=[],[]
    for market in MARKETS[:2]:
        for rule,orders in plans.items():
            result,ledger=evaluate(list(schedule({},orders,True)),{},bars,market,BOUNDARY,right=END,
                                   size_rule=sizing("half_evening",set()))
            if result[10] or (rule=="laggard" and
                    not math.isclose(result[3],float(refs[market.label]["net"]),abs_tol=1e-10)):
                raise ValueError("Invalid December comparison")
            rows.append([market.label,rule,*result[:4],result[5]])
            log.extend([market.label,rule,*r] for r in ledger)
            print(market.label,rule,result[:2],f"{result[3]:+.3%}",flush=True)
    save_csv(OUT/"december.csv","market rule active wins losses net dd",rows)
    save_csv(OUT/"december_trades.csv","market rule day extra pair entry_utc last_sale_utc paid reason residual pnl",log)


def audit():
    rows=read("days")
    idx=resample(len(list(months(START,STOP))))
    out=[]
    for market in MARKETS[:2]:
        for rule in RULES:
            parts=[(r["day"],r["type"],float(r["gain"]),int(r["count"])) for r in rows
                   if r["period"]=="full" and r["market"]==market.label and r["rule"]==rule]
            days=calendar(parts)
            if rule=="laggard":
                ref=days
            dates=sorted(ref.keys()|days.keys())
            effect=sensitivity({d:ref.get(d,0.) for d in dates},{d:days.get(d,0.) for d in dates},idx)
            evening=[gain for _,kind,gain,n in parts if kind=="extra" and n]
            wins=[v for v in evening if v>0]
            losses=[v for v in evening if v<0]
            out.append([market.label,rule,len(evening),len(wins),len(losses),np.mean(wins),
                        np.mean(losses),min(evening),*effect])
    save_csv(OUT/"audit.csv","market rule evenings wins losses mean_win mean_loss worst delta "
             "p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",out)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download",action="store_true")
    audit()
    extension(p.parse_args().download)
