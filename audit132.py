"""Independent clock reconstruction and reconciliation of all policy ledgers."""
import json
from collections import defaultdict
import numpy as np
from score132 import ROOT,b,m,a,SC,ARMS,WINDOWS,OUTLIER,version,schedule,PAIRS


def clocks():
    inputs=a.ready94.load(b.h.archive.ROOT/"signals.json")["archives"]
    verified=a.panel.verified()
    truth=schedule()
    count=0
    for month in sorted(set(d[:7] for d in b.DAYS)):
        days=[d for d in b.DAYS if d[:7]==month]
        panel=b.h.load_month(month,days,inputs,verified)
        for day,raw in zip(days,panel,strict=True):
            ends=np.arange(20,1336,5)
            px=raw[ends-1,:,3]
            past=raw[ends-16,:,3]
            vol=np.vstack((np.zeros((1,8)),raw[:,:,5].cumsum(0)))
            active=(vol[ends]>vol[ends-5])&(vol[ends-15]>vol[ends-20])
            ranking=np.where(active,px/past,np.inf)
            result={}
            for arm in ARMS:
                level=int(arm[-1])
                market=level if arm.startswith("broad") else 1
                valid=(((px<=past*(1-market/100))&active).sum(1)>=4)&((px<=past*(1-level/100))&active).any(1)
                if valid.any():
                    j=np.flatnonzero(valid)[0]
                    result[arm]=(int(ends[j]),int(ranking[j].argmin()))
            m.check(result==truth.get(day,{}),"Clock mismatch "+day)
            count+=len(result)
    return count


def accounts(report):
    trades=defaultdict(list)
    daily=defaultdict(dict)
    events={(r["day"],r["arm"]):r for r in b.rows("events.csv")}
    signals=schedule()
    m.check(len(events)==sum(map(len,signals.values())),"Lost event")
    for (d,arm),r in events.items():
        m.check(signals[d][arm]==(int(r["minute"]),m.ASSETS.index(r["asset"])),"Wrong asset")
    for file in ("orders.csv","daily.csv"):
        for r in b.rows(file):
            key=tuple(r[k] for k in ("window","scenario","arm","sample"))
            if file=="orders.csv":
                trades[key].append(r)
            else:
                m.check(r["day"] not in daily[key],"Duplicate day")
                daily[key][r["day"]]=float(r["net"])
    checked=0
    for w,days in WINDOWS.items():
        result=report["periods"][w]
        for x,y in PAIRS:
            attr=result["attribution"][x+"_vs_"+y]
            diff=sum(float(events[d,k]["net"])*sign for d in days for k,sign in ((x,1),(y,-1)) if (d,k) in events)
            m.check(abs(diff-sum(v["delta"] for v in attr.values()))<1e-8," attribution")
        for sc in SC:
            for arm in ARMS:
                rec=result["scenarios"][sc]["arms"][arm]
                full=daily[w,sc,arm,"standard"]
                m.check(sorted(full,key=full.get,reverse=True)[:3]==rec["omitted"],"Wrong omitted dates")
                for tag,skip in (("standard",[]),("ex3",rec["omitted"]),("without_oct10",[OUTLIER])):
                    if tag=="without_oct10" and OUTLIER not in days:
                        continue
                    key=w,sc,arm,tag
                    net=dict.fromkeys(days,0.)
                    txs=trades.pop(key)
                    cash=10000.
                    expected=[d for d in days if d not in skip and (d,arm) in events]
                    m.check([t["day"] for t in txs]==expected,"Wrong dates or halt")
                    for t in txs:
                        d=t["day"]
                        source=events[d,arm]
                        m.check(t["minute"]==source["minute"] and t["asset"]==source["asset"] and
                                abs(min(125.,cash*.0125)-float(t["cap"]))<1e-8,"Wrong order")
                        net[d]=float(t["net"])
                        cash+=net[d]
                    obs=daily.pop(key)
                    m.check(tuple(obs)==tuple(days) and len(txs)==rec[tag]["submitted"] and
                            sum(t["filled"]=="True" for t in txs)==rec[tag]["filled"] and
                            abs(sum(net.values())-rec[tag]["net"])<1e-7,"Ledger mismatch")
                    np.testing.assert_allclose(list(net.values()),list(obs.values()),atol=1e-8,rtol=0.)
                    checked+=1
    m.check(not daily and not trades,"Unexpected accounts")
    return checked


def run():
    path=ROOT/"result.json"
    info=a.ready94.load(path)
    m.check(info["code"]==version() and all(m.digest(ROOT/k)==v for k,v in info["files"].items()),"Bad results")
    report=dict(accounts=accounts(info),clocks=clocks(),source=m.digest(path),code=m.digest(m.BASE/"audit132.py"))
    m.atomic(ROOT/"audit.json",json.dumps(report,indent=2))
    print(report)


if __name__=="__main__":
    m.lower_priority()
    run()
