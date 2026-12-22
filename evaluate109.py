"""Paired execution of timing decisions. All accounts independently capitalized."""
import json
import numpy as np
import choice109 as c
from choice109 import ROOT,f,x,r,s,m,a,o,b
from check108 import match,transaction

ARMS=("flow","bars","normal","early")
SCENARIOS={"normal":(x.WINDOWS["normal"],x.WINDOWS["early"]),
           "thin":(x.WINDOWS["thin"],x.WINDOWS["early_thin"]),
           "late":(x.WINDOWS["late"],x.Window(30,60,3))}


def rule(decision,arm,scenario):
    early=decision[arm][2] if arm in ("flow","bars") else arm=="early"
    return SCENARIOS[scenario][int(early)]


def update(acc,day,evt,timing,book,cache):
    acc.daily[day]=0.
    if not evt or day in acc.excluded or acc.halt:
        return 0
    cap=min(o.f.TICKET,acc.cash*o.f.PLAN["limit"])
    at,asset=evt["immediate"],evt["asset"]
    key=(timing,cap)
    if key not in cache:
        tx=x.order(book,at,cap,timing)
        witness=transaction(book,at,cap,timing)
        m.check(bool(tx)==bool(witness),"Inconsistent liquidity")
        if tx:
            fields,reason,marks=witness
            m.check(reason==tx.reason,"Stop mismatch")
            for k,val in fields.items():
                match(val,getattr(tx,k))
            np.testing.assert_allclose(marks,tx.marks,atol=1e-7,rtol=0.)
        cache[key]=tx
    tx=cache[key]
    acc.orders.append((day,at,asset,0.,0.,0.,cap,tx is not None,tx.net if tx else 0.))
    if tx is None:
        return 0
    acc.ledger.append((day,at,asset,cap,tx))
    marks=acc.cash+tx.marks
    peaks=np.maximum.accumulate(np.r_[acc.peak,marks])[1:]
    acc.drawdown=max(acc.drawdown,float((1-marks/peaks).max()))
    acc.peak=float(peaks[-1])
    start=acc.cash
    acc.cash+=tx.net
    acc.daily[day]=acc.cash-start
    if tx.left or acc.drawdown>=x.q.HALT:
        acc.halt=("inventory" if tx.left else "drawdown")+" "+day
    return 1


def replay(grid,choices,files):
    accounts={}
    count=0
    labels={}
    for pass_no in (0,1):
        active={}
        for arm in ARMS:
            for scenario in SCENARIOS:
                if not pass_no:
                    variants=dict(standard=(),without_oct10=(r.OUTLIER,))
                else:
                    daily=accounts[arm,scenario,"standard"].daily
                    variants=dict(ex3=tuple(sorted(daily,key=daily.get,reverse=True)[:3]))
                for variant,omit in variants.items():
                    active[arm,scenario,variant]=x.q.Account(arm,scenario,excluded=omit,diagnostics=False)
        for day,item in grid.items():
            cache={}
            ev=item["signal"]
            book=r.tape.read(day,ev["asset"],files) if ev else None
            if ev and not pass_no:
                labels[day]=b.labels(book,ev["immediate"])
            for (arm,sc,kind),acc in active.items():
                timing=rule(choices[day],arm,sc) if ev else None
                count+=update(acc,day,ev,timing,book,cache)
        accounts.update(active)
    return accounts,labels,count


def describe(ledger,reference):
    result={}
    for scenario in SCENARIOS:
        stats={}
        daily={}
        for arm in ARMS:
            stats[arm]={kind:dict(**acc.summary(),omitted=list(acc.excluded),
                stops=sum(t.reason=="risk" for *_,t in acc.ledger),oct10=acc.daily.get(r.OUTLIER))
                for (k,sc,kind),acc in ledger.items() if arm==k and sc==scenario}
            daily[arm]=list(ledger[arm,scenario,"standard"].daily.values())
        for arm,target in reference[scenario].items():
            for kind,fields in target.items():
                row=stats[arm][kind]
                m.check(all(row[k]==fields[k] for k in row),"Different reference account")
        bounds={}
        for arm in ("normal","early","bars"):
            paired=r.perf.bootstrap(daily["flow"],daily[arm])
            bounds[arm]=paired["vs_price"]
            bounds["cash"]=paired["vs_cash"]
        result[scenario]=dict(arms=stats,bounds=bounds)
    return result


def diagnostics(pop,choices,labels,models,output):
    days=list(choices)
    diff=np.array([labels[d][0]-labels[d][1] for d in days])
    metrics={}
    for name in ("bars","flow"):
        values=[choices[d][name] for d in days]
        prob=np.array([row[1] for row in values])
        net=np.array([row[0] for row in values])
        early=np.array([row[2] for row in values])
        info=a.reliability(prob,diff>0,np.full(len(diff),models[name]["base_probability"]),days)
        info.update(mse=float(np.mean((net-diff)**2)),base_mse=float(np.mean((models[name]["base_net"]-diff)**2)),
            early=int(early.sum()),early_better=int((diff[early]>0).sum()),better_if_fast=int((diff>0).sum()),
            early_difference=float(diff[early].sum()))
        metrics[name]=info
    for d in days:
        output.append([pop,d,*labels[d],*choices[d]["bars"],*choices[d]["flow"]])
    return metrics


def failures(groups,metrics):
    issues=[]
    for pop,stats in metrics.items():
        for k in ("brier","mse"):
            if stats["flow"][k]>=min(stats["bars"][k],stats["flow"]["base_"+k]):
                issues.append(pop+"/"+k)
    for name,bounds in groups["shocks"]["normal"]["bounds"].items():
        if bounds["low"]<=0:
            issues.append("vs_"+name)
    for sc,entry in groups["shocks"].items():
        for key,row in entry["arms"]["flow"].items():
            if row["net"]<=0 or row["residual"] or row["halt"]:
                issues.append(sc+"/"+key)
        if entry["arms"]["flow"]["standard"]["active_days"]<30:
            issues.append(sc+"/sample")
    return issues


def run():
    grids,checks,models=c.load()
    code=c.version()
    prev=a.ready94.load(x.ROOT/"result.json")["groups"]["prints"]["variants"]
    mild=a.ready94.load(f.ROOT/"result.json")["groups"]["combined"]
    ref={"shocks":{k:dict(normal=prev[k]) for k in SCENARIOS},
         "dips":{k:dict(normal=mild[k]["arms"]["immediate"]) for k in SCENARIOS}}
    ref["shocks"]["normal"]["early"]=prev["early"]
    ref["shocks"]["thin"]["early"]=prev["early_thin"]
    files=r.tape.manifest()
    count=0
    outcomes=[]
    groups={}
    diagnostics_all={}
    accounts={}
    for pop,grid in grids.items():
        ledger,labels,checked=replay(grid,checks[pop],files)
        count+=checked
        accounts[pop]=ledger
        groups[pop]=describe(ledger,ref[pop])
        diagnostics_all[pop]=diagnostics(pop,checks[pop],labels,models,outcomes)
        for sc,res in groups[pop].items():
            print(pop,sc,{arm:round(row["standard"]["net"],3) for arm,row in res["arms"].items()},flush=True)
    file=ROOT/"outcomes.csv"
    m.save_csv(file,"population day early normal bars_net bars_prob bars_early flow_net flow_prob flow_early",outcomes)
    hashes=r.save_ledgers(accounts,ROOT)
    errors=failures(groups,diagnostics_all)
    m.check(c.version()==code and files==r.tape.manifest(),"Changed evaluation inputs")
    result=dict(source=code,predictions=m.digest(ROOT/"predictions.csv"),outcomes=m.digest(file),files=hashes,
                checked=count,groups=groups,metrics=diagnostics_all,failed=errors,passed=not errors)
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print("verified",count,errors)


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"evaluate109.lock") as locked:
        if locked:
            run()
