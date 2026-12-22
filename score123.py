"""Paired daily differences, including zero days, plus separate probability diagnostics."""
import csv
import json
import numpy as np
import ev123 as extra
from replay123 import ROOT,PRIMARY,CLOCK,COHORTS,POLICIES,o,m,a,z,ref


def inputs():
    groups,history=extra.read()
    info=a.ready94.load(ROOT/"ev.json")
    m.check(info["code"]==m.digest(m.BASE/"ev123.py") and info["source"]==m.digest(ROOT/"replay.json")
            and info["sha"]==m.digest(ROOT/"ev.csv"),"Changed EV results")
    with (ROOT/"ev.csv").open(newline="") as src:
        for r in csv.DictReader(src):
            group=groups[extra.key(r)]
            m.check("ev" not in group,"Duplicate EV")
            group["ev"]=r
    m.check(all("ev" in v for v in groups.values()),"Missing EV")
    return groups,history


def diagnostic(fit):
    folds=[item["quality"] for item in fit["folds"].values()]
    result={}
    for weight,fields in (("n",("brier","baseline","mean_ev","mean_actual","actual","predicted")),
                          ("sells",("sell_ev","sell_actual","sell_win"))):
        n=sum(r[weight] for r in folds)
        result[weight]=n
        for key in fields:
            result[key]=sum(r[weight]*r[key] for r in folds if r[weight])/n if n else None
    return result


def compare(series,key):
    pnl=series[key]
    diff=pnl-series["four"]
    top=np.argsort(-diff,kind="stable")[:3]
    keep=np.ones(len(pnl),bool)
    keep[top]=False
    bounds={k:ref.sim.perf.bootstrap(pnl,series[k])["vs_price"] for k in POLICIES[:-1]}
    return dict(vs=bounds,removed=[CLOCK[i] for i in top],gain_ex3=float(diff[keep].sum()),
                net_ex3=float(pnl[keep].sum()),net_ex3_own=float(np.sort(pnl)[:-3].sum()))


def evaluate(rows,traces,cal):
    daily={}
    stats={}
    n=len(rows)
    filled=sum(g["four"]["filled"]=="True" for g in rows.values())
    for name in (*POLICIES,"ev"):
        pnl=np.zeros(len(CLOCK))
        durations=[]
        advantage=[]
        actual=[]
        residual=0
        wins=0
        for idx,group in rows.items():
            r=group[name]
            base=group["four"]
            day,at=idx[1],int(idx[3])
            if base["filled"]!="True":
                m.check(float(r["net"])==0 and r["reason"]=="miss","Bad miss")
                continue
            net=float(r["net"])
            pnl[CLOCK.index(day)]+=net
            durations.append(int(r["trigger"])-at)
            residual+=int(float(r["left"])>0)
            wins+=net>0
            if r["reason"]=="sell":
                signal=next(v for v in traces[idx] if v[0]==int(r["trigger"]))
                advantage.append(signal[2])
                actual.append((net-float(base["net"]))/float(base["paid"]))
        stats[name]=dict(net=float(pnl.sum()),winners=wins,sells=len(advantage),
                         earlier_helped=sum(v>0 for v in actual),residuals=residual,
                         predicted_gain_bp=float(np.mean(advantage)*10000) if advantage else None,
                         realized_gain_bp=float(np.mean(actual)*10000) if actual else None,
                         median_minutes=float(np.median(durations)) if durations else None,
                         by_period={date:float(pnl[sl].sum()) for date,sl in cal.items()})
        daily[name]=pnl
    for name in ("learned","ev"):
        stats[name].update(compare(daily,name))
    days=len({k[1] for k,v in rows.items() if v["four"]["filled"]=="True"})
    return dict(submitted=n,filled=filled,active_days=days,results=stats)


def run():
    groups,history=inputs()
    fit=a.ready94.load(ROOT/"fit.json")
    m.check(fit["code"]==z.version(),"Wrong fit")
    calendar={a.DAYS[sl.start]:slice(sl.start-z.u.START,sl.stop-z.u.START) for _,_,sl in z.u.folds()}
    table={}
    passed=True
    for cohort in COHORTS:
        table[cohort]={}
        for sc in o.SCENARIOS:
            rows={k:v for k,v in groups.items() if k[0]==cohort and k[2]==sc}
            result=evaluate(rows,history,calendar)
            table[cohort][sc]=result
            if cohort=="noon":
                m.check([k[1] for k in rows]==list(CLOCK),"Missing diagnostic dates")
            if cohort==PRIMARY:
                x=result["results"]["learned"]
                passed=passed and result["active_days"]>=30 and x["net"]>0 and x["gain_ex3"]>0 and (
                    x["net_ex3"]>0 and x["net_ex3_own"]>0 and x["vs"]["four"]["net"]>0 and
                    not x["residuals"]) and (sc!="normal" or all(v["low"]>0 for v in x["vs"].values()))
            print(cohort,sc,result["filled"],[(k,round(v["net"],2)) for k,v in result["results"].items()])
    out=dict(passed=passed,quality=diagnostic(fit),cohorts=table,code=m.digest(m.BASE/"score123.py"),
             source=m.digest(ROOT/"ev.json"))
    m.atomic(ROOT/"result.json",json.dumps(out,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
