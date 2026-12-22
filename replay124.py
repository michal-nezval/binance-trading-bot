"""Paired first-alert exit test with exact original order sizes and no reinvestment."""
import json
import numpy as np
import ev123
import replay123 as ref
import model124 as model
from model124 import v,ROOT,a,m,u,bootstrap
from alerts124 import STEP,H,o
from replay123 import q,CLOCK,COHORTS,PRIMARY

FIELDS="cohort day scenario minute asset cap filled paid qty stop original last alert risk stopped other gain now sale_last sell left"


def version():
    return dict(model.version(),**{k:m.digest(m.BASE/k) for k in ("replay124.py","ev123.py","replay123.py",
         "reports/alerts124/fit.json","reports/seller123/replay.csv","reports/seller123/decisions.csv")})


def trade(market,at,cap,sc,fields,predict):
    start=at//STEP
    alert=[]
    def decide(t,state):
        age=t-start
        if age==H:
            return 1.,.5,.5
        if state[0,v.CHANGE]>v.DROP:
            return -1.,.5,.5
        m.check(0<age<H and not alert,"Wrong alert")
        x=v.features(fields[t:t+1],state,np.array([age]))
        risk,stopped,other,gain,_=predict(x)[0]
        alert.append((t*STEP,risk,stopped,other,gain))
        # Always measure both alternatives at this exact first decision.
        return 1.,float(risk),.5
    tx=q.order(market,start,cap,sc,decide,False)
    ref.verify(market,at,cap,sc,tx,alert[0][0] if alert else at+240)
    return tx,alert[0] if alert else None


def replay(fit):
    _,x,orders=ref.inputs()
    original_groups,_=ev123.read()
    groups={(*idx[:-1],float(idx[-1])):row for idx,row in original_groups.items()}
    m.check(len(groups)==len(original_groups),"Non-unique purchase")
    files=ref.ref.sim.tape.manifest()
    rows=[]
    for _,_,test in u.folds():
        start=a.DAYS[test.start]
        item=fit["folds"][start]
        seller=model.Model(start,item["hashes"])
        scale=a.Calibration(**item["scale"])
        def predict(inputs):
            return seller.evaluate(inputs,scale)
        for di in range(test.start,test.stop):
            day=a.DAYS[di]
            books={}
            last={}
            for key,sc,at,k,cap,target in orders[day]:
                asset=m.ASSETS[k]
                idx=(key,day,sc,str(at),asset,float(cap))
                base=groups.pop(idx)["four"]
                if k not in books:
                    books[k]=ref.ref.sim.tape.read(day,asset,files)
                tx,alert=trade(books[k],at,cap,sc,x[di,:,k],predict)
                m.check((tx is not None)==(base["filled"]=="True") and last.get((key,sc),-1)<at,
                        "Unmatched buy or overlapping trade")
                original=float(base["net"])
                now=0. if tx is None else tx.net
                if tx is not None:
                    ref.check.match(tx.qty,float(base["qty"]))
                    ref.check.match(tx.paid,float(base["paid"]))
                    if alert:
                        m.check(alert[0]==tx.trigger<int(base["trigger"]),"Unreachable alternative")
                    else:
                        ref.check.match(original,now)
                sell=bool(alert and alert[4]>0.)
                finish=-1 if tx is None else tx.last
                last[key,sc]=max(finish,int(base["last"]))
                values=alert if alert else (-1,None,None,None,None)
                row=(*idx,tx is not None,float(base["paid"]),float(base["qty"]),base["reason"]=="risk",
                     original,int(base["last"]),*values,now,finish,sell,
                     (tx.left if sell else float(base["left"])))
                rows.append(dict(zip(FIELDS.split(),row,strict=True)))
        print(start,len(rows),flush=True)
    m.check(not groups,"Skipped reference")
    return rows


def summary(rows):
    hold,all_out,learned=np.zeros((3,len(CLOCK)))
    active=set()
    changed=set()
    saving=[]
    for r in rows:
        day=r["day"]
        i=CLOCK.index(day)
        if r["filled"]:
            active.add(day)
        hold[i]+=r["original"]
        all_out[i]+=r["now"]
        learned[i]+=r["now"] if r["sell"] else r["original"]
        if r["sell"]:
            changed.add(day)
            saving.append(r["now"]-r["original"])
    gain=learned-hold
    drop=np.argsort(-gain,kind="stable")[:3]
    keep=np.ones(len(gain),bool)
    keep[drop]=False
    groups={}
    for label,flag in (("stop",True),("other",False)):
        subset=[r for r in rows if r["filled"] and r["stop"]==flag]
        groups[label]=dict(n=len(subset),alerts=sum(r["alert"]>=0 for r in subset),
             sold=sum(r["sell"] for r in subset),gain=sum(r["now"]-r["original"] for r in subset if r["sell"]))
    return dict(n=len(rows),filled=sum(r["filled"] for r in rows),days=len(active),changed_days=len(changed),
                alerts=sum(r["alert"]>=0 for r in rows),sold=len(saving),helped=sum(v>0 for v in saving),
                hold=float(hold.sum()),all_out=float(all_out.sum()),learned=float(learned.sum()),
                vs_hold=bootstrap(learned,hold)["vs_price"],vs_all=bootstrap(learned,all_out)["vs_price"],
                gain_ex3=float(gain[keep].sum()),net_ex3=float(learned[keep].sum()),
                residuals=sum(r["left"]>0 for r in rows),events=groups)


def run():
    code=version()
    fit=a.ready94.load(ROOT/"fit.json")
    m.check(fit["code"]==model.version(),"Wrong model")
    rows=replay(fit)
    results={}
    passed=fit["passed"]
    for key in COHORTS:
        results[key]={}
        for sc in o.SCENARIOS:
            subset=[r for r in rows if r["cohort"]==key and r["scenario"]==sc]
            result=summary(subset)
            results[key][sc]=result
            if key==PRIMARY:
                valid=(result["changed_days"]>=30 and result["learned"]>0 and result["gain_ex3"]>0 and
                       result["net_ex3"]>0 and result["vs_hold"]["net"]>0 and not result["residuals"] and
                       (sc!="normal" or min(result["vs_hold"]["low"],result["vs_all"]["low"])>0))
                passed=passed and valid
    m.check(code==version(),"Changed evidence")
    path=ROOT/"trades.csv"
    m.save_csv(path,FIELDS,[tuple(r.values()) for r in rows])
    out=dict(code=code,sha=m.digest(path),cohorts=results,passed=bool(passed))
    m.atomic(ROOT/"result.json",json.dumps(out,allow_nan=False,indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
