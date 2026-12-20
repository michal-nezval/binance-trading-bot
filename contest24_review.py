"""Chronological model comparison against identical, frozen opportunities."""
import csv
import json
import math
from pathlib import Path
from collections import Counter

from contest24 import Contest,METHODS
from contest24_archive import DEST,SESSIONS,OUT,lower_priority
from learner24 import DAY,MARGIN,MIN,MIN_TRAIN,evaluate_path,dump
from market import stamp
from report import atomic,save_csv

ARMS=("base",*METHODS)


def load(path):
    with path.open(encoding="utf-8") as file:
        return list(csv.DictReader(file))


def batch(day):
    items=load(DEST/(day+".csv"))
    start=last=stamp(day)
    for i,r in enumerate(items,1):
        t,now=int(r["decision"]),int(r["processed"])
        if not (int(r["id"])==i and start<=t<start+DAY and last<=now<start+DAY):
            raise ValueError("Invalid timeline")
        last=now
        if r["status"] not in ("gap","skip","done"):
            raise ValueError("Incomplete session")
        if r["status"]=="done":
            end=int(r["closed"])
            if not (now<end<start+DAY and float(r["cost"])>0 and math.isfinite(float(r["pnl"]))):
                raise ValueError("Invalid outcome")
    return items


def score(r,model):
    return dict(base=bool(int(r["allowed"])),**model.scores(json.loads(r["features"])))


def selected(pred,key):
    return pred["base"] if key=="base" else pred[key]>MARGIN


def ledger(entries,key):
    """Matched completed paths. Also count attempted entries lost to gaps on that same path."""
    busy=0
    counts=Counter()
    value=10000.
    missed=wins=skipped=pending=0
    trades=[]
    for r,pred in entries:
        t=int(r["decision"])
        day=t//DAY
        if not selected(pred,key) or t<busy or counts[day]>=3:
            continue
        if r["status"]!="done":
            if r["status"]=="skip":
                skipped+=1
            elif r["status"] in ("pending","holding"):
                pending+=1
            else:
                missed+=1
            continue
        pnl=float(r["pnl"])*min(1.,value*.0125/float(r["cost"]))
        value+=pnl
        wins+=int(pnl>0)
        busy=int(r["closed"])+30*MIN
        counts[day]+=1
        trades.append([key,r["id"],r["asset"],t,int(r["closed"]),r["kind"],pnl])
    ref=[(int(r["decision"]),int(r["closed"]),float(r["pnl"]),float(r["cost"]),selected(p,key))
         for r,p in entries if r["status"]=="done"]
    if evaluate_path(ref,4)!=(len(trades),value-10000.):
        raise ValueError("Portfolio did not reconcile")
    return trades,dict(arm=key,n=len(trades),wins=wins,net=value-10000.,missing=missed,skipped=skipped,pending=pending)


def errors(entries,arm,kind=None):
    sample=[(p[arm]-float(r["pnl"])/float(r["cost"]))**2 for r,p in entries
            if r["status"]=="done" and (kind is None or r["kind"] in kind)]
    return len(sample),math.fsum(sample)


def walk(batches):
    history=[]
    previous=0
    for day,items in batches:
        cutoff=stamp(day)
        if cutoff<=previous:
            raise ValueError("Sessions must be in increasing date order")
        previous=cutoff
        history=[row for row in history if row[0]>=cutoff-90*DAY]
        if len(history)>=MIN_TRAIN:
            model=Contest(history,cutoff)
            entries=[(r,score(r,model)) for r in items]
            yield day,model,entries
        history.extend((int(r["closed"]),json.loads(r["features"]),float(r["pnl"])/float(r["cost"]))
                       for r in items if r["status"]=="done")


def verify_archive(batches):
    calendar=load(DEST/"calendar.csv")
    if tuple(r["day"] for r in calendar)!=SESSIONS:
        raise ValueError("Incomplete L2 panel")
    for r,(_,items) in zip(calendar,batches,strict=True):
        count=Counter(x["status"] for x in items)
        if [len(items),count["done"],count["gap"],count["skip"]]!=[
                int(r[k]) for k in ("observations","trained","interrupted","skips")]:
            raise ValueError("Opportunity mismatch")
    if calendar[-7:-1]!=load(OUT/"replay.csv"):
        raise ValueError("Account replay changed")
    # Replicate the previous 6-day experiment with its original, shorter training history.
    for (day,model,entries),old in zip(walk(batches[-7:-1]),load(OUT/"forward.csv"),strict=True):
        if (day!=old["day"] or model.n!=int(old["train_n"])
                or sum(r["status"]=="done" for r,p in entries)!=int(old["complete"])):
            raise ValueError("Training sample changed")
        for arm,prefix in (("base","reference"),("ridge","model")):
            _,result=ledger(entries,arm)
            if (result["n"]!=int(old[prefix+"_n"]) or
                    not math.isclose(result["net"],float(old[prefix+"_net"]),abs_tol=1e-8)):
                raise ValueError("Previous comparison changed")


def main():
    batches=[(day,batch(day)) for day in SESSIONS]
    verify_archive(batches)
    daily,orders,forecasts,quality=[],[],[],[]
    for day,model,entries in walk(batches):
        for r,p in entries:
            forecasts.append([day,r["id"],r["decision"],r["asset"],r["kind"],r["status"],model.n,
                              int(p["base"]),*(p[k] for k in METHODS),model.mean,
                              float(r["pnl"])/float(r["cost"]) if r["status"]=="done" else None])
        for arm in ARMS:
            trades,result=ledger(entries,arm)
            orders.extend([day,*trade] for trade in trades)
            daily.append(dict(day=day,train=model.n,complete=sum(r["status"]=="done" for r,p in entries),
                              total=len(entries),**result))
        for r,p in entries:
            p["mean"]=model.mean
        for arm in ("mean",*METHODS):
            for kind,subset in (("all",None),("bounce",("pressure","bounce"))):
                n,sse=errors(entries,arm,subset)
                quality.append(dict(day=day,arm=arm,kind=kind,n=n,sse=sse))
    for name,records in [("daily",daily),("errors",quality)]:
        save_csv(DEST/(name+".csv")," ".join(records[0]),[list(r.values()) for r in records])
    save_csv(DEST/"predictions.csv","day id decision asset kind status train base ridge neighbors trees mean outcome",forecasts)
    save_csv(DEST/"trades.csv","day arm id asset decision closed kind net",orders)
    template=Path(__file__).with_name("contest24_review.html").read_text(encoding="utf-8")
    atomic(DEST/"index.html",template.replace("__DATA__",dump(dict(daily=daily,quality=quality))))
    for arm in ARMS:
        rows=[r for r in daily if r["arm"]==arm]
        print(arm,*(sum(r[k] for r in rows) for k in ("complete","total","n","wins","net","missing")))


if __name__=="__main__":
    lower_priority()
    main()
