"""Paired timing, transaction and displayed depth audit of all 104 USDC drops."""
import json
import numpy as np
import depth108
import check108
import execution108 as x
from execution108 import r,m,o,s,a,p,ROOT,WINDOWS,PRIMARY,SEC


def version():
    return {f:m.digest(m.BASE/f) for f in ("plan108.json","timing108.py","check108.py","depth108.py",
        "execution108.py","audit99.py","reports/shocks104/result.json","reports/shocks104/audit.json",
        "reports/book94/inputs.json","book94.py","availability92.py",*p.version(),*s.version())}


def attribution(daily):
    def split(base,change_a,change_b,both):
        v=(daily[change_a]-daily[base]+daily[both]-daily[change_b])/2
        w=(daily[change_b]-daily[base]+daily[both]-daily[change_a])/2
        np.testing.assert_allclose(v+w,daily[both]-daily[base],atol=1e-8)
        return float(v.sum()),float(w.sum())
    entry,exit_cost=split("normal","slow_buy","slow_sale","late")
    volume,slippage=split("normal","half","higher_slip","thin")
    return dict(entry=entry,sale=exit_cost,volume=volume,slippage=slippage)


def study(accounts,reference):
    variants={}
    daily={}
    for name in WINDOWS:
        main=accounts["immediate",name,"standard"]
        daily[name]=np.array(list(main.daily.values()))
        variants[name]={kind:dict(**acc.summary(),omitted=list(acc.excluded),
                stops=sum(t.reason=="risk" for *_,t in acc.ledger),oct10=acc.daily.get(r.OUTLIER))
                for (_,arm,kind),acc in accounts.items() if arm==name}
        if name in o.SCENARIOS:
            m.check(variants[name]==reference[name]["arms"]["immediate"],"Control mismatch "+name)
        vitals=variants[name]["standard"]
        vitals.update(paid=float(sum(t.paid for *_,t in main.ledger)),
            completed_within_15s=sum(t.buy_last<(minute*60+WINDOWS[name].start+15)*SEC
                and t.paid>=cap-1e-8 for day,minute,k,cap,t in main.ledger))
    bounds=r.perf.bootstrap(daily["early"],daily["normal"])
    bounds["vs_normal"]=bounds.pop("vs_price")
    return dict(variants=variants,bounds=bounds,attribution=attribution(daily))


def issues(groups):
    failures=[]
    for label,group in groups.items():
        variants=group["variants"]
        if variants["early"]["standard"]["net"]<=variants["normal"]["standard"]["net"]:
            failures.append(label+"/improvement")
        for arm in PRIMARY:
            if label=="combined" and variants[arm]["standard"]["active_days"]<30:
                failures.append(arm+"/sample")
            for kind,row in variants[arm].items():
                if row["net"]<=0 or row["halt"] or row["residual"]:
                    failures.append("/".join([label,arm,kind]))
    for key,bounds in groups["combined"]["bounds"].items():
        if bounds["low"]<=0:
            failures.append(key)
    if groups["combined"]["variants"]["late"]["ex3"]["net"]<=0:
        failures.append("slow_execution_ex3")
    return failures


def load(data):
    files=r.tape.manifest()
    old=p.inventory()
    books={}
    for day,row in data.items():
        ev=row["signal"]
        if ev:
            market=p.original(old[day],ev) if day in old else r.tape.read(day,ev["asset"],files)
            np.testing.assert_array_equal(market.close,r.raw_event("USDC",day,ev)[:,3])
            books[day]=market
    m.check(len(books)==55 and r.tape.manifest()==files,"Missing events")
    return books


def run():
    code=version()
    data=s.load()
    reference=a.ready94.load(p.ROOT/"result.json")
    audit=a.ready94.load(p.ROOT/"audit.json")
    m.check(audit["source"]==code["reports/shocks104/result.json"] and
            reference["inputs"]==p.version(),"Changed comparison")
    ROOT.mkdir(exist_ok=True,parents=True)
    blocks={k:data[k] for k in ("old_usdc","prints")}
    blocks["combined"]={**blocks["old_usdc"],**blocks["prints"]}
    depth=depth108.run(blocks["prints"])
    print("depth",depth,flush=True)
    markets=load(blocks["combined"])
    accounts={}
    count=0
    groups={}
    for name,events in blocks.items():
        accounts[name]=runs=x.accounts(events,markets)
        groups[name]=study(runs,reference["groups"][name])
        count+=check108.verify(events,markets,runs)
        print(name,groups[name]["bounds"],groups[name]["attribution"],flush=True)
    rows=[]
    for (_,name,kind),acc in accounts["combined"].items():
        if kind=="standard":
            rows.extend([name,d,t,k,cap,tx.paid,tx.price,tx.buy_first,tx.buy_last,tx.trigger,tx.reason,
                         tx.sell_first,tx.sell_last,tx.net] for d,t,k,cap,tx in acc.ledger)
    m.save_csv(ROOT/"clocks.csv","arm day minute asset budget paid price buy_first_us buy_last_us trigger reason sell_first_us sell_last_us net",rows)
    hashes=r.save_ledgers(accounts,ROOT)
    hashes["clocks"]=m.digest(ROOT/"clocks.csv")
    failures=issues(groups)
    result=dict(groups=groups,inputs=code,depth=depth,files=hashes,checked=count,failed=failures,passed=not failures)
    m.check(code==version(),"Changed timing inputs")
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))
    print("checked",count,"failed",failures)


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"timing108.lock") as locked:
        if locked:
            run()
