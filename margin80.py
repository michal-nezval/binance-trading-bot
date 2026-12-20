"""Assess score reliability and a single economic reserve before the next proposal."""
from pathlib import Path
import json
import numpy as np
from bench80 import (BASE,ARMS,DATES,ASSETS,TICKET,read,digest,check,compare,save_csv,lower_priority,
                     frozen,panels,execute,baseline,evaluate,evidence,utc,rates)

OUT = Path("reports/margin80")
SPEC = json.loads(Path("plan80.json").read_text())


def reserve(scores,direct,minimum):
    if scores.shape!=direct.shape or scores.ndim!=3 or not np.isfinite(direct).all():
        raise ValueError("Invalid scores")
    mask = scores.argmax(2)[...,None]==np.arange(scores.shape[2])
    return np.where(mask & (scores>0) & (direct>minimum),scores,0.)


def diagnostics(p):
    observed = {(r["arm"],r["decision"],r["asset"]):r for r in read("trades.csv",BASE)
                if (r["quote"],r["scenario"])==("USDC","normal")}
    events = []
    _,_,buy,sell = rates("normal")
    for d,now,day in panels("USDC"):
        for arm in ARMS:
            signals = p[arm,"USDC"][d]
            for i in np.flatnonzero(signals.max(1)>0):
                i = int(i)
                a = int(signals[i].argmax())
                pred = p["single","USDC"][d,i,a]
                check(pred>0,"No positive direct forecast")
                key = arm,utc(now+i*900000),ASSETS[a]
                trade = observed.pop(key,None)
                old = baseline(day,a,i,TICKET,"normal")
                new = execute(day,a,i,TICKET,"normal")
                actual = float(trade["net"]) if trade else None
                if trade:
                    same = execute(day,a,i,float(trade["budget"]),"normal")
                    compare(actual,same[7])
                gross = new[6]-new[3]/buy if new else 0.
                friction = gross-new[7] if new else 0.
                events.append([*key,pred,signals[i,a],0. if old is None else old[7]*10000/TICKET,
                               0. if new is None else new[7]*10000/TICKET,gross,friction,int(trade is not None),actual])
    check(not observed,"Missing executed proposals")
    save_csv(OUT/"opportunities.csv","arm decision asset direct_bp rank_bp net78_bp net79_bp gross costs entered ledger_net",events)
    rows = []
    for arm in ARMS:
        for period in ("all","2025","2026"):
            for sample in ("proposed","entered"):
                base = [r for r in events if r[0]==arm and (period=="all" or r[1].startswith(period))
                        and (sample=="proposed" or r[9])]
                for label,left,right in (("all",0,np.inf),("0-15",0,15),("15-30",15,30),("30-60",30,60),("60+",60,np.inf)):
                    group = [r for r in base if left<r[3]<=right]
                    if group:
                        rows.append([arm,period,sample,label,len(group),len({r[1][:10] for r in group}),
                                     *[np.mean([r[j] for r in group]) for j in (3,5,6)],
                                     sum(r[6]>0 for r in group),
                                     sum(r[10] for r in group) if sample=="entered" else None])
    save_csv(OUT/"calibration.csv","arm period sample band proposals days pred_bp actual78_bp actual79_bp wins79 ledger_net",rows)


def main():
    lower_priority()
    check(digest(BASE/"result.json")==SPEC["control"],"Changed model 79")
    OUT.mkdir(exist_ok=True,parents=True)
    p = frozen()
    diagnostics(p)
    scores = {k:reserve(v,p["single",k[1]],SPEC["reserve_bp"]) for k,v in p.items()}
    passed = evaluate(OUT,scores,{arm:arm for arm in ARMS},SPEC["primary"])
    evidence(OUT,SPEC,passed,["margin80.py","plan80.json"],("opportunities.csv","calibration.csv"))


if __name__=="__main__":
    main()
