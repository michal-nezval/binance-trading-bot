"""Recreate decisions from frozen monthly coefficients, then replay the complete account."""
import csv
import math
from dataclasses import replace

import numpy as np

from btc_lead_delay import calendar
from daily_switch import evaluate
from exit_learning import OUT,REF,AGES,NAMES,RULES,describe,score,signal
from exit_sensitivity import resample,sensitivity
from exits import MARKETS
from market import utc
from premium_combined import paired
from prior_drop import cases
from prior_size import sizing
from regime_test import START,END
from report import save_csv
from spot_archive import months


def load_models():
    groups={}
    with (OUT/"models.csv").open(encoding="utf-8") as file:
        for r in csv.DictReader(file):
            key=r["month"],int(r["age"])
            if r["last_training_entry_utc"][:7]>=key[0] or int(r["count"])<80:
                raise ValueError("Invalid training cutoff")
            groups.setdefault(key,[]).append(r)
    if not groups:
        raise ValueError("No frozen models")
    models={}
    for key,rows in groups.items():
        if [r["feature"] for r in rows]!=NAMES or len({r["mean"] for r in rows})!=1:
            raise ValueError("Changed model columns")
        center,scale,weights=(np.array([float(r[k]) for r in rows]) for k in ("center","scale","weight"))
        if not np.all(scale>0) or not np.isfinite([center,scale,weights]).all():
            raise ValueError("Invalid weights")
        models[key]=(None,None,float(rows[0]["mean"]),center,scale,weights)
    return models


def choose(t,bars,policy,models):
    orders={}
    if bars[1][5]*bars[1][6]*MARKETS[0].participation<10:
        return orders
    for age in AGES:
        inputs=describe(bars,age,policy)
        if inputs is None:
            break
        model=models.get((utc(t)[:7],age))
        mean=model[2] if model else None
        pred=score(model,inputs) if model else None
        for key in RULES:
            if key not in orders and signal(key,age,mean,pred):
                orders[key]=age
    return orders


def schedule(plan,bars,models):
    selected={}
    for group in plan:
        for t,batch,policy in group:
            if policy:
                o,=batch
                selected[t]=choose(t,bars[o.pair,t],policy,models)
    with (OUT/"choices.csv").open(encoding="utf-8") as file:
        choices={(int(r["time"]),r["rule"]):int(r["age"]) for r in csv.DictReader(file)
                 if int(r["time"]) in selected}
    if choices!={(t,k):age for t,actions in selected.items() for k,age in actions.items()}:
        raise ValueError("Frozen coefficients and decisions differ")
    return {key:[[(t,batch,replace(p,close_age=selected[t].get(key,0)) if p else None)
                  for t,batch,p in group] for group in plan] for key in RULES}


def run():
    models=load_models()
    with (REF/"summary.csv").open(encoding="utf-8") as file:
        refs={(r["period"],r["market"],r["rule"]):r for r in csv.DictReader(file)}
    idx=resample(len(list(months(START,END))))
    rows,trades,changes=[],[],[]
    for label,left,right,plan,trend,bars,_ in cases():
        if label=="2021":
            continue
        if label!="recent":
            variants=schedule(plan,bars,models)
        for market in MARKETS[:2]:
            history={}
            for key,variant in variants.items():
                parts=history[key]=[]
                result,ledger=evaluate(variant,trend,bars,market,left,right=right,
                                       parts=parts,size_rule=sizing("half_evening",set()))
                if result[9] or result[10]:
                    raise ValueError("Incomplete exit or missed primary")
                if key in ("hour","original"):
                    ref=refs[label,market.label,key]
                    for j,k in enumerate("active wins losses net cagr dd evening_net".split()):
                        if not math.isclose(result[j],float(ref[k]),abs_tol=1e-9):
                            raise ValueError("Reference mismatch "+k)
                relative,ex3=paired(history["original"],parts)
                actual=[v for _,k,v,n in parts if k=="extra" and n]
                early=sum(r[1] and r[6]=="age" for r in ledger)
                ids=label,market.label,key
                rows.append([*ids,*result[:7],len(actual),sum(v>0 for v in actual),early,relative,ex3])
                print(*ids,result[1],early,*(f"{v:+.3%}" for v in
                      (result[3 if label=="december" else 4],result[6],relative,ex3)),flush=True)
                if label!="recent":
                    trades.extend([*ids,*r] for r in ledger)
                if label=="full" and key in ("model","guard"):
                    for ref in ("original","hour","mean"):
                        changes.append([market.label,key,ref,*sensitivity(
                            calendar(history[ref]),calendar(parts),idx)])
    save_csv(OUT/"summary.csv","period market rule active wins losses net cagr dd evening_net buys evening_wins "
             "early relative ex3",rows)
    save_csv(OUT/"ledger.csv","period market rule day extra pair entry_utc last_sale_utc paid reason residual pnl",trades)
    save_csv(OUT/"sensitivity.csv","market rule reference delta p05 p95 delta_ex3 cagr_p05 cagr_p95 removed_days",changes)


if __name__=="__main__":
    run()
