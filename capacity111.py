"""Paper capacity study with all trades, depth coverage and independent ledger checks."""
import csv
import json
import timing108 as t
import size111 as z
from size111 import ROOT,m,s,r,a,q,o,SIZES,RULES,match


def depth():
    meta=a.ready94.load(t.ROOT/"result.json")
    file=t.ROOT/"depth.csv"
    m.check(meta["inputs"]==t.version() and meta["depth"]["digest"]==m.digest(file),"Changed depth")
    with file.open(newline="") as src:
        rows=[row for row in csv.DictReader(src) if row["valid"]=="1"]
    m.check(len(rows)==meta["depth"]["available"],"Wrong depth count")
    return dict(observed=len(rows),missing=meta["depth"]["missing"],
                sizes={size:{k:sum(float(row[k])>=size for row in rows)
                       for k in ("ask1_quote","ask5_quote","bid5_quote")} for size in SIZES})


def verify(events,runs):
    count=0
    for (arm,sc,kind),acc in runs.items():
        main=runs[arm,sc,"standard"]
        skip=sorted(main.daily,key=main.daily.get,reverse=True)[:3] if kind=="ex3" else (
            [r.OUTLIER] if kind=="without_oct10" else [])
        m.check(list(acc.excluded)==skip and list(acc.daily)==list(events),"Unmatched paths")
        orders=iter(acc.orders)
        trades=iter(acc.ledger)
        peak=cash=q.INITIAL
        dd=0.
        halt=""
        for day,item in events.items():
            net=0.
            ev=item["signal"]
            if ev and not halt and day not in skip:
                cap=min(cash/q.INITIAL,1.)*float(arm)
                order=next(orders)
                m.check(order[:3]==(day,ev["immediate"],ev["asset"]),"Wrong signal")
                match(order[6],cap)
                if order[7]:
                    entry=next(trades)
                    tx=entry[-1]
                    m.check(entry[:3]==order[:3] and 0<tx.paid<=order[6]<=cash,"Incorrect spend")
                    match(entry[3],cap)
                    net=tx.gross-tx.fees-tx.slip
                    match(tx.net,net)
                    match(tx.marks[-1],net)
                    for mark in tx.marks:
                        peak=max(peak,cash+mark)
                        dd=max(dd,1-(cash+mark)/peak)
                    if tx.left or dd>=q.HALT:
                        halt=("inventory" if tx.left else "drawdown")+" "+day
                    count+=1
                match(order[8],net)
            match(acc.daily[day],net)
            cash+=net
        m.check(acc.halt==halt and next(orders,None) is None and next(trades,None) is None,"Unmatched fills")
        match(acc.cash,cash)
        match(acc.drawdown,dd)
    return count


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan111.json","size111.py","capacity111.py",
            "reports/timing108/result.json","reports/timing108/depth.csv",*t.version())}


def run():
    code=version()
    data=s.load()
    blocks={k:data[k] for k in ("old_usdc","prints")}
    blocks["combined"]={**blocks["old_usdc"],**blocks["prints"]}
    ref=a.ready94.load(t.p.ROOT/"result.json")
    m.check(ref["inputs"]==t.p.version() and len(blocks["combined"])==993,"History changed")
    quotes=depth()
    print("depth",quotes,flush=True)
    full=t.load(blocks["combined"])
    cache={}
    def fetch(day,at,cap,sc):
        key=day,at,cap,sc
        if key not in cache:
            cache[key]=z.checked(full[day],at,cap,RULES[sc])
        return cache[key]
    ledgers={}
    groups={}
    count=0
    for name,events in blocks.items():
        ledgers[name]=runs=z.runs(events,fetch)
        count+=verify(events,runs)
        groups[name]=z.summarize(runs,ref["groups"][name])
        print(name,{sc:[round(y["standard"]["net"],3) for y in group["arms"].values()]
                   for sc,group in groups[name].items()},flush=True)
    ROOT.mkdir(exist_ok=True,parents=True)
    hashes=r.save_ledgers(ledgers,ROOT)
    errors=z.failures(groups)
    result=dict(inputs=code,depth=quotes,groups=groups,files=hashes,checked=count,distinct_orders=len(cache),
                passed=not errors,failed=errors)
    m.check(version()==code,"Changed calculations")
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print(count,errors)


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"capacity111.lock") as locked:
        if locked:
            run()
