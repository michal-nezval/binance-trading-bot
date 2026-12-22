"""Cross-check every outcome with the previously packed execution grid and audit accounts."""
from collections import defaultdict
import csv
import json
import numpy as np
from score131 import ROOT,TEST,ARMS,SC,m,a,o,z,version,read


def rows(name):
    with (ROOT/name).open(newline="") as src:
        yield from csv.DictReader(src)


def outcomes():
    a.ready94.labels()
    with (o.OUT/"ledger.csv").open(newline="") as src:
        ledger={(r["day"],r["asset"]):r for r in csv.DictReader(src)}
    signals={(d,r["minute"],r["asset"]):r for d,group in read().items() for r in group}
    n=len(signals)
    grouped=defaultdict(list)
    for r in rows("events.csv"):
        prior=signals.pop((r["day"],r["minute"],r["asset"]))
        m.check(all(prior[k]==r[k] for k in ("deep","drop","shape","size","p_shape","p_size")),"Changed forecast")
        grouped[r["day"],r["asset"]].append(r)
    m.check(not signals,"Lost outcomes")
    sc=SC.index("normal")
    for key,group in grouped.items():
        data=o.read(*key,ledger[key])
        for r in group:
            slot=int(r["minute"])//5
            ix=o.position(slot,slot+12)
            done=data["finish"][sc,ix]
            net=data["net"][sc,ix] if done!=o.MISSING else 0.
            m.check((done!=o.MISSING)==(float(r["paid"])>0) and done!=o.RESIDUAL and
                    abs(net-float(r["net"]))<1e-7,"Packed execution mismatch")
    return n


def accounts(info):
    daily=defaultdict(dict)
    orders=defaultdict(list)
    signals={(day,r["minute"],r["asset"]):r for day,group in read().items() for r in group}
    for path in ("daily.csv","orders.csv"):
        for r in rows(path):
            key=r["scenario"],r["arm"],r["sample"]
            if path=="daily.csv":
                m.check(r["day"] not in daily[key],"Duplicate date")
                daily[key][r["day"]]=float(r["net"])
            else:
                event=signals[r["day"],r["minute"],r["asset"]]
                m.check(key[1]=="all" or float(event[key[1]])>0,"Unapproved trade")
                orders[key].append(r)
    extra={}
    for sc in SC:
        extra[sc]={}
        for arm in ARMS:
            ref=info["scenarios"][sc]["arms"][arm]
            full=daily[sc,arm,"standard"]
            m.check(sorted(full,key=full.get,reverse=True)[:3]==ref["omitted"],"Wrong omitted dates")
            extra[sc][arm]=dict(oct10=full["2025-10-10"],net2026=sum(v for d,v in full.items() if d>="2026-01-01"))
            for tag in ("standard","ex3"):
                key=sc,arm,tag
                net=dict.fromkeys(TEST,0.)
                txs=orders.pop(key)
                cash=10000.
                for t in txs:
                    d=t["day"]
                    m.check(tag=="standard" or d not in ref["omitted"],"Excluded trade")
                    m.check(abs(min(125.,cash*.0125)-float(t["cap"]))<1e-8,"Wrong capital")
                    net[d]+=float(t["net"])
                    cash+=float(t["net"])
                obs=daily.pop(key)
                m.check(tuple(obs)==tuple(TEST) and len(txs)==ref[tag]["submitted"] and
                        sum(t["filled"]=="True" for t in txs)==ref[tag]["filled"] and
                        abs(sum(net.values())-ref[tag]["net"])<1e-7,"Ledger mismatch")
                np.testing.assert_allclose(list(net.values()),list(obs.values()),atol=1e-8,rtol=0.)
    m.check(not daily and not orders,"Unknown accounts")
    return extra


def verify_size():
    train=list(rows("training.csv"))
    counts=defaultdict(int)
    for r in train:
        m.check(r["day"] in z.TRAIN,"Training date")
        counts[r["day"]]+=1
    slope=sum(float(r["gross"])*z.BUY/(counts[r["day"]]*float(r["drop"])) for r in train)/sum(
        float(r["paid"])/counts[r["day"]] for r in train)
    for r in rows("scores.csv"):
        value=(1+slope*float(r["drop"]))*z.SELL/z.BUY-1
        m.check(abs(value-float(r["size"]))<1e-10,"Constant fraction mismatch")
    return slope


def run():
    path=ROOT/"result.json"
    info=a.ready94.load(path)
    m.check(info["code"]==version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad results")
    report=dict(slope=verify_size(),diagnostics=accounts(info),cases=outcomes(),accounts=len(SC)*len(ARMS)*2,
                source=m.digest(path),code=m.digest(m.BASE/"audit131.py"))
    m.atomic(ROOT/"audit.json",json.dumps(report,indent=2))
    print(report["cases"],report["accounts"],report["slope"])


if __name__=="__main__":
    m.lower_priority()
    run()
