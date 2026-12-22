"""Paired counterfactuals on the frozen order list, keeping original inventory and time."""
from collections import defaultdict
import csv
import json
import numpy as np
import account95 as q
import check108 as check
import score116 as ref
import seller123 as z
from seller123 import ROOT,a,m,o,u,d,data

PRIMARY="short107_consensus"
CLOCK=u.CALENDAR
COHORTS=(PRIMARY,"short107_calibrated","long62_consensus","long62_calibrated","noon")
POLICIES=("four","hour","five","learned")
STEP=o.f.STEP


def inputs():
    fit=a.ready94.load(ROOT/"fit.json")
    m.check(fit["code"]==z.version() and fit["ready"]==a.verified(),"Changed fit")
    older=ROOT.parent/"long122"
    audit=a.ready94.load(older/"audit.json")
    old=a.ready94.load(older/"result.json")
    m.check(m.digest(older/"result.json")==audit["files"]["result.json"] and
            m.digest(older/"orders.csv")==old["files"]["orders.csv"],"Unverified controls")
    x=z.predictors().reshape(len(a.DAYS),data.SLOTS,d.W,len(u.NAMES))
    out=defaultdict(list)
    with (older/"orders.csv").open(newline="") as stream:
        for r in csv.DictReader(stream):
            key=r["model"]+"_"+r["rule"]
            if key in COHORTS and r["sample"]=="all" and r["period"] in ("early","recent"):
                m.check(r["day"] in CLOCK and r["filled"]=="True","Unexpected reference")
                out[r["day"]].append((key,r["scenario"],int(r["minute"]),m.ASSETS.index(r["asset"]),
                                      float(r["cap"]),float(r["net"])))
    for day in CLOCK:
        k=int(np.argmin(x[a.DAYS.index(day),720//STEP,:,z.NAMES.index("r60")]))
        out[day].extend(("noon",sc,720,k,o.f.TICKET,None) for sc in o.SCENARIOS)
    return fit,x,out


def verify(market,at,cap,sc,trade,requested):
    delay,share,buy,sell=o.f.rates(sc)
    unit=o.f.MINUTE
    first=at+delay
    spent,qty,_,_=check.take(market.buy,first*unit,(first+1)*unit,cap/buy,share)
    if not qty:
        m.check(trade is None,"Phantom purchase")
        return
    m.check(trade is not None and at<requested<=at+240 and requested%5==0,"Invalid decision")
    trigger=requested
    for t in range(first,requested):
        if market.close[t]<=spent/qty*(1-o.f.PLAN["stop"]):
            trigger=t+1
            break
    sold,cash,times,_=check.take(market.sell,(trigger+delay)*unit,1440*unit,qty,share)
    last=1439 if qty-sold>qty*1e-12 else times[-1]//unit
    m.check((first,trigger,trigger+delay,last)==(trade.first,trade.trigger,trade.sale,trade.last),"Bad clock")
    for left,right in ((qty,trade.qty),(spent*buy,trade.paid),(cash*sell-spent*buy,trade.net),
                       (cash-spent,trade.gross)):
        check.match(left,right)


def compare(market,at,cap,sc,x,model,scale):
    m.check(at%STEP==0 and at//STEP<z.K,"Bad entry slot")
    b=at//STEP
    decisions=[]
    def learned(t,state):
        m.check(b<t<=b+z.H,"Unreachable position")
        if t==b+z.H:
            return 1.,.5,.5
        row=np.column_stack((x[t:t+1],state))
        prob,ev=model.evaluate(row,scale)
        sell=bool(z.decide(prob[0],ev[0]))
        decisions.append((t*STEP,float(prob[0]),float(ev[0]),sell))
        return 1. if sell else -1.,float(prob[0]),scale.prior
    results={}
    for policy,hold in zip(POLICIES,(240,60,5,None),strict=True):
        def fixed(t,state):
            return 1. if (t-b)*STEP>=hold else -1.,.5,.5
        tx=q.order(market,b,cap,sc,learned if hold is None else fixed,diagnostics=False)
        request=at+(hold or 240)
        if hold is None and decisions and decisions[-1][-1]:
            request=decisions[-1][0]
        verify(market,at,cap,sc,tx,request)
        if policy!="four":
            base=results["four"]
            m.check((base is None)==(tx is None) and (tx is None or
                    ((tx.first,tx.qty,tx.paid)==(base.first,base.qty,base.paid)
                     and tx.trigger<=base.trigger)),"Unequal inventory or extended hold")
        results[policy]=tx
    return results,decisions


def run():
    fit,x,orders=inputs()
    files=ref.sim.tape.manifest()
    rows=[]
    history=[]
    for _,_,test in u.folds():
        start=a.DAYS[test.start]
        item=fit["folds"][start]
        m.check(item["cal_last"]==a.DAYS[test.start-2] and item["last"]==a.DAYS[test.stop-1],"Model date error")
        model=z.Seller(start,item["hashes"])
        scale=a.Calibration(**item["scale"])
        for i in range(test.start,test.stop):
            day=a.DAYS[i]
            books={}
            last={}
            for key,sc,minute,k,cap,target in orders[day]:
                if k not in books:
                    books[k]=ref.sim.tape.read(day,m.ASSETS[k],files)
                group,signals=compare(books[k],minute,cap,sc,x[i,:,k],model,scale)
                identity=(key,day,sc,minute,m.ASSETS[k],cap)
                if target is not None:
                    check.match(target,group["four"].net)
                for policy,tx in group.items():
                    m.check(last.get((key,sc,policy),-1)<minute,"Overlapping trade")
                    if tx is None:
                        rows.append((*identity,policy,False,0,0,-1,-1,0,0,"miss"))
                        continue
                    last[key,sc,policy]=tx.last
                    reason="risk" if tx.reason=="risk" else ("sell" if policy=="learned"
                           and tx.trigger<minute+240 else "time")
                    rows.append((*identity,policy,True,tx.paid,tx.qty,tx.trigger,tx.last,
                                 tx.net,tx.left,reason))
                history.extend((*identity,*v) for v in signals)
        print(start,len(rows),len(history),flush=True)
    m.save_csv(ROOT/"replay.csv","cohort day scenario minute asset cap policy filled paid qty trigger last net left reason",rows)
    m.save_csv(ROOT/"decisions.csv","cohort day scenario minute asset cap now p advantage sell",history)
    info=dict(code={k:m.digest(m.BASE/k) for k in ("replay123.py","account95.py","check108.py","tape100.py")},
              files={k:m.digest(ROOT/k) for k in ("fit.json","replay.csv","decisions.csv")})
    m.atomic(ROOT/"replay.json",json.dumps(info,indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
