"""Audit exports and compare the selected set with retrospective matched subsets."""
from collections import defaultdict
import json
import math
import numpy as np
import score157 as s
from score157 import f,g,m,ROOT,LOAD,e


def random_subsets(net,kept,strata,repeats=50000):
    # Descriptive only. Match on realized fill strata even though unavailable at decision time.
    rng=np.random.default_rng(157)
    m.check(len(net)==len(kept)==len(strata) and np.isfinite(net).all(),"Bad population")
    totals=np.zeros(repeats)
    for group in sorted(set(strata)):
        mask=np.array([v==group for v in strata])
        sample=net[mask]
        count=int(kept[mask].sum())
        if count==0:
            continue
        if count==len(sample):
            totals+=sample.sum()
            continue
        ids=np.argpartition(rng.random((repeats,len(sample))),count-1,axis=1)[:,:count]
        totals+=sample[ids].sum(1)
    target=net[kept].sum()
    return dict(total=len(net),selected=int(kept.sum()),observed=float(target),
                mean=float(totals.mean()),exceed=int((totals>=target-1e-8).sum()),runs=repeats,
                interval=np.quantile(totals,[.025,.975]).tolist())


def samples(decisions):
    blocks,books,x,models=e.inputs()
    out={}
    for sc in ("normal","combined_stress"):
        net=[]
        picked=[]
        period=[]
        bucket=[]
        for d,(book,key) in sorted(books.items()):
            trade=e.checked(book,500,e.RULES[sc],"learned",key,x,models)
            if trade is None:
                continue
            net.append(trade.net)
            picked.append(bool(int(decisions[d,"regime"]["take"])))
            period.append(int(d in blocks["prints"]))
            bucket.append((period[-1],0 if trade.paid<250 else 1 if trade.paid<500-1e-7 else 2))
        y=np.array(net)
        ok=np.array(picked)
        out[sc]=dict(period=random_subsets(y,ok,period),paid=random_subsets(y,ok,bucket),
                     skipped=float(y[~ok].sum()),skipped_winners=int((y[~ok]>0).sum()))
    return out


def check_model(decisions):
    info=LOAD(ROOT/"input.json")
    m.check(info["code"]==g.version() and all(m.digest(ROOT/k)==v for k,v in info["data"].items()),"Input drift")
    for name,sha in info["files"].items():
        folder=g.t.CACHE if "2021-" in name else g.p.h.spot.ROOT
        m.check(m.digest(folder/name)==sha,"Archive drift")
    rows=f.read("training.csv")
    weights=defaultdict(float)
    seen=set()
    for r in rows:
        day=r["day"]
        key=(day,int(r["minute"]))
        m.check(key not in seen and day<=g.END and day not in {d for _,d in g.t.GAPS},"Bad training day")
        seen.add(key)
        weights[day]+=float(r["weight"])
        outcomes=[float(r[k]) for k in ("normal","late")]
        v=sum(max(-1,min(1,y/float(r["selected"]))) for y in outcomes)/2
        m.check(abs(v-float(r["value"]))<1e-12 and sum(y>0 for y in outcomes)==2*float(r["win"]),"Bad label")
    m.check(all(abs(x-1)<1e-12 for x in weights.values()),"Bad weights")
    trained=LOAD(ROOT/"model.json")["models"]
    m.check(trained==f.fit(rows,g.END),"Refit failed")
    for r in f.read("signals.csv"):
        for name,pair in trained.items():
            features=[float(r[k]) for k in g.FIELDS]
            if name=="depth":
                features=features[:2]
            row=decisions[r["day"],name]
            for k,model in pair.items():
                z=model["coef"][0]+sum(c*(x-mu)/sd for c,x,mu,sd in
                    zip(model["coef"][1:],features,model["mean"],model["sd"],strict=True))
                target=1/(1+math.exp(-z)) if k=="win" else z
                m.check(abs(target-float(row["probability" if k=="win" else "value"]))<1e-12,"Prediction mismatch")


def ledger(info,decisions):
    def group(filename):
        by=defaultdict(dict)
        for row in f.read(filename):
            key=tuple(row[k] for k in ("window","sale","cost","model","kind"))
            m.check(row["day"] not in by[key],"Duplicate day")
            by[key][row["day"]]=row
        return by
    daily=group("daily.csv")
    orders=group("orders.csv")
    fills=0
    count=0
    for w,days in e.prior.WINDOWS.items():
        for sale in s.EXITS:
            for sc in e.RULES:
                for name in s.ARMS:
                    for kind in ("standard","ex3"):
                        key=w,sale,sc,name,kind
                        stats=info["groups"][w][sale][sc][name][kind]
                        path={d:float(r["net"]) for d,r in daily.pop(key).items()}
                        subset=orders.pop(key,{})
                        m.check(list(path)==list(days) and len(subset)==stats["submitted"],"Missing days")
                        if kind=="standard":
                            skip=sorted(path,key=path.get,reverse=True)[:3]
                            m.check(not stats["omitted"],"Omission in full run")
                        else:
                            m.check(stats["omitted"]==skip,"Incorrect exclusion")
                        cash=10000.
                        n=0
                        for d,v in path.items():
                            r=subset.get(d)
                            signal=decisions.get((d,"regime" if name=="all" else name))
                            required=signal and (name=="all" or signal["take"]=="1") and d not in stats["omitted"]
                            required=required and (not stats["halt"] or d<=stats["halt"].split()[-1])
                            m.check(bool(r)==bool(required),"Order mismatch")
                            if r:
                                m.check((r["asset"],r["minute"])==(signal["asset"],signal["minute"]) and
                                        abs(float(r["cap"])-min(500,cash*.05))<1e-7,"Clock or size")
                                n+=int(r["filled"])
                            m.check(abs(v-(float(r["net"]) if r else 0))<1e-7,"Wrong day result")
                            cash+=v
                        m.check(n==stats["filled"] and abs(cash-10000-stats["net"])<1e-7,"Unbalanced")
                        count+=1
                        fills+=n
    m.check(not orders and not daily and fills==info["checked"],"Unexpected records")
    return count


def run():
    info=LOAD(ROOT/"result.json")
    m.check(s.version()==info["code"] and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Stale result")
    decisions=s.read()
    check_model(decisions)
    paths=ledger(info,decisions)
    result=dict(source=m.digest(ROOT/"result.json"),audit=m.digest(m.BASE/"audit157.py"),
                accounts=paths,random=samples(decisions))
    print(result)
    m.atomic(ROOT/"audit.json",json.dumps(result,indent=2))


if __name__=="__main__":
    m.lower_priority()
    run()
