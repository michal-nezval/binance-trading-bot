"""Exploratory ablation. Removing the probability gate can only advance an exit."""
from collections import defaultdict
import csv
import json
from replay123 import ROOT,m,a,q,check,ref,verify,STEP,z,POLICIES

KEY=("cohort","day","scenario","minute","asset","cap")


def key(r):
    return tuple(r[k] for k in KEY)


def read():
    info=a.ready94.load(ROOT/"replay.json")
    m.check(all(m.digest(ROOT/k)==v for k,v in info["files"].items()) and
            all(m.digest(m.BASE/k)==v for k,v in info["code"].items()),"Wrong replay")
    groups=defaultdict(dict)
    history=defaultdict(list)
    with (ROOT/"replay.csv").open(newline="") as s:
        for r in csv.DictReader(s):
            group=groups[key(r)]
            m.check(r["policy"] not in group,"Repeated trade")
            group[r["policy"]]=r
    with (ROOT/"decisions.csv").open(newline="") as s:
        for r in csv.DictReader(s):
            history[key(r)].append((int(r["now"]),float(r["p"]),float(r["advantage"]),r["sell"]=="True"))
    m.check(set(history)<=set(groups),"Unmatched decisions")
    for idx,group in groups.items():
        m.check(tuple(group)==POLICIES,"Missing policy")
        item=group["learned"]
        minute=int(item["minute"])
        trigger=int(item["trigger"])
        sold=item["reason"]=="sell"
        sequence=history[idx]
        m.check([r[0] for r in sequence]==list(range(minute+STEP,trigger+int(sold),STEP)),
                "Incomplete holding history")
        for t,p,value,action in sequence:
            m.check(action==z.decide(p,value) and action==(sold and t==trigger),"Noncausal sale")
    return groups,history


def first_positive(sequence):
    return next((t for t,_,v,_ in sequence if v>0.),None)


def run():
    groups,history=read()
    files=ref.sim.tape.manifest()
    prev=None
    rows=[]
    for idx,group in groups.items():
        _,day,sc,minute,asset,cap=idx
        at=int(minute)
        original=group["learned"]
        t=first_positive(history[idx])
        if t is None or t==int(original["trigger"]):
            rows.append((*idx,original["trigger"],original["last"],original["net"],original["left"],original["reason"]))
            continue
        m.check(at<t<int(original["trigger"]),"Unobserved continuation")
        if prev!=(day,asset):
            market=ref.sim.tape.read(day,asset,files)
            prev=day,asset
        def predict(slot,state):
            return 1. if slot*STEP==t else -1.,.5,.5
        tx=q.order(market,at//STEP,float(cap),sc,predict,False)
        verify(market,at,float(cap),sc,tx,t)
        m.check(tx.trigger==t and tx.reason=="model","Counterfactual mismatch")
        check.match(tx.qty,float(original["qty"]))
        check.match(tx.paid,float(original["paid"]))
        rows.append((*idx,t,tx.last,tx.net,tx.left,"sell"))
    m.save_csv(ROOT/"ev.csv","cohort day scenario minute asset cap trigger last net left reason",rows)
    info=dict(code=m.digest(m.BASE/"ev123.py"),source=m.digest(ROOT/"replay.json"),sha=m.digest(ROOT/"ev.csv"))
    m.atomic(ROOT/"ev.json",json.dumps(info,indent=2))
    print(len(rows))


if __name__=="__main__":
    m.lower_priority()
    run()
