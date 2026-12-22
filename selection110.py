"""Evaluate the four-way alternative and isolate single-asset selection at constant size."""
import json
import numpy as np
import panel110 as panel
import basket110 as b
from panel110 import m,o,s,r,a,OUT
from check108 import match


def version():
    return {f:m.digest(m.BASE/f) for f in ("execution108.py","check108.py","basket110.py","selection110.py",
            "reports/selection110/panel.json",*panel.version())}


def load():
    meta=a.ready94.load(OUT/"panel.json")
    events=a.ready94.load(OUT/"selection.json")
    m.check(meta["inputs"]==panel.version() and meta["selection"]==m.digest(OUT/"selection.json")
            and len(events)==55 and len(meta["files"])==440,"Changed panel")
    markets={}
    for d,entry in events.items():
        for k in m.ASSETS:
            path=panel.path(d,k)
            item=meta["files"][path.name]
            m.check(item["tag"][:3]==[d,k,entry["minute"]],"Incorrect tape window")
            markets[d,k]=r.tape.t.read(path,d,k,item["record"])
    return events,markets


def selection(events,fetch):
    rows=[]
    for day,ev in events.items():
        for sc in o.SCENARIOS:
            for i,asset in enumerate(m.ASSETS):
                tx=fetch(day,asset,o.f.TICKET,sc)
                order=ev["rank"].index(asset)+1 if asset in ev["rank"] else 0
                rows.append(dict(day=day,scenario=sc,minute=ev["minute"],asset=asset,
                                 change=ev["returns"][i],rank=order,filled=int(tx is not None),
                                 paid=tx.paid if tx else 0.,net=tx.net if tx else 0.,
                                 risk=int(tx is not None and tx.reason=="risk"),left=tx.left if tx else 0.))
    m.check(len(rows)==55*8*3,"Missing alternatives")
    m.save_csv(OUT/"alternatives.csv"," ".join(rows[0]),[list(row.values()) for row in rows])
    return rows


def summary(rows):
    return dict(count=len(rows),fills=sum(v["filled"] for v in rows),
                paid=sum(v["paid"] for v in rows),net=sum(v["net"] for v in rows),
                wins=sum(v["net"]>0 for v in rows),stops=sum(v["risk"] for v in rows),
                open=sum(v["left"]>0 for v in rows))


def attribution(days,rows):
    lookup={d:[] for d in days}
    for v in rows:
        if v["day"] in lookup:
            lookup[v["day"]].append(v)
    buckets={k:[] for k in ("worst","all","next_three")}
    comparisons=[]
    for d,vals in lookup.items():
        if not vals:
            for series in buckets.values():
                series.append(0.)
            continue
        ranked={v["rank"]:v["net"] for v in vals if v["rank"]}
        m.check(len(vals)==8 and all(i in ranked for i in range(1,5)),"Missing comparison")
        avg=sum(v["net"] for v in vals)/8
        other=sum(ranked[i] for i in (2,3,4))/3
        buckets["worst"].append(ranked[1])
        buckets["all"].append(avg)
        buckets["next_three"].append(other)
        comparisons.append((ranked[1],avg,other))
    values=np.asarray(comparisons)
    selected=[v for area in lookup.values() for v in area]
    result=dict(days=len(values),assets={k:summary([v for v in selected if v["asset"]==k]) for k in m.ASSETS},
                ranks={i:summary([v for v in selected if v["rank"]==i]) for i in range(1,9)})
    for index,key in enumerate(("all","next_three"),1):
        diff=values[:,0]-values[:,index]
        bounds=r.perf.bootstrap(buckets["worst"],buckets[key])["vs_price"]
        match(bounds["net"],diff.sum())
        result[key]=dict(mean_path_net=float(sum(buckets[key])),better=int((diff>0).sum()),
            equal=int((diff==0).sum()),median=float(np.median(diff)),difference=bounds)
    return result


def verify_accounts(ledgers,events):
    # Independently integrate the account trajectory by minute from changes in marked inventory.
    count=0
    for (arm,sc,variant),acc in ledgers.items():
        cash=peak=b.q.INITIAL
        dd=0.
        halted=False
        orders=iter(acc.orders)
        trades=iter(acc.ledger)
        for day,net in acc.daily.items():
            if day not in events or day in acc.excluded or halted:
                match(net,0.)
                continue
            ev=events[day]
            assets=b.choose(arm,ev)
            cap=min(o.f.TICKET,cash*o.f.PLAN["limit"])/len(assets)
            delta=np.zeros(1440)
            for k in assets:
                ticket=next(orders)
                m.check(ticket[:3]==(day,ev["minute"],k),"Wrong leg")
                match(ticket[6],cap)
                if ticket[7]:
                    entry=next(trades)
                    m.check(entry[:3]==ticket[:3],"Wrong fill")
                    match(entry[3],cap)
                    tx=entry[-1]
                    match(tx.gross-tx.fees-tx.slip,ticket[-1])
                    delta[tx.first:tx.last+1]+=np.diff(tx.marks,prepend=0.)
                    halted=halted or tx.left>0
                    count+=1
                else:
                    match(ticket[-1],0.)
            path=cash+np.cumsum(delta)
            match(path[-1]-cash,net)
            for mark in path:
                peak=max(mark,peak)
                dd=max(dd,1-mark/peak)
            cash=path[-1]
            halted=halted or dd>=b.q.HALT
        match(dd,acc.drawdown)
        match(cash,acc.cash)
        m.check(bool(acc.halt)==halted and next(orders,None) is None and next(trades,None) is None,
                "Unexpected remaining orders")
    return count


def run():
    code=version()
    ref=a.ready94.load(m.BASE/"reports/shocks104/result.json")
    audit=a.ready94.load(m.BASE/"reports/shocks104/audit.json")
    m.check(audit["source"]==code["reports/shocks104/result.json"],"Prior control not verified")
    events,markets=load()
    cache={}
    def fetch(day,asset,cap,scenario):
        key=day,asset,cap,scenario
        if key not in cache:
            cache[key]=b.checked(markets[day,asset],events[day]["minute"],cap,scenario)
        return cache[key]
    rows=selection(events,fetch)
    blocks=dict(old_usdc=s.dates("2024-04-01",s.START),prints=s.dates(s.START,s.END),
                combined=s.dates("2024-04-01",s.END))
    groups={}
    comparisons={}
    ledgers={}
    count=0
    for label,days in blocks.items():
        accounts=b.replay(days,events,fetch)
        count+=verify_accounts(accounts,events)
        groups[label]=b.describe(accounts,ref["groups"][label])
        ledgers[label]=accounts
        comparisons[label]={sc:attribution(days,[row for row in rows if row["scenario"]==sc])
                            for sc in o.SCENARIOS}
        for sc,row in groups[label].items():
            print(label,sc,{arm:[round(v["net"],3) for v in item.values()]
                            for arm,item in row["arms"].items()},flush=True)
    files=r.save_ledgers(ledgers,OUT)
    files["alternatives"]=m.digest(OUT/"alternatives.csv")
    issues=b.failures(groups)
    m.check(version()==code,"Selection inputs changed")
    result=dict(inputs=code,groups=groups,comparison=comparisons,files=files,checked=count,
                independent_orders=len(cache),failed=issues,passed=not issues)
    m.atomic(OUT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print("verified",count,issues)


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"selection110.lock") as locked:
        if locked:
            run()
