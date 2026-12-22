"""Separate ticket sizing, exit distance, and staged liquidation for the same opportunities."""
import csv
import json
import numpy as np
import ladder128 as x
from ladder128 import r,m,o,z,ROOT,ARMS,SCENARIOS,WINDOWS,check,s,jitter127
from performance95 import bootstrap


def version():
    return dict(x.version(),**{k:m.digest(m.BASE/k) for k in ("score128.py","reports/seconds127/jitter.csv")})


def selection():
    history=x.history()
    for day,asset,book,at,tick in z.selected():
        prev=m.DAYS[m.DAYS.index(day)-1]
        yield day,asset,book,at,tick,x.volatility(history[prev,asset],book.close,at+z.STEP)


def rules():
    return {**SCENARIOS,**{str(sec):z.Timing("grid",sec,60) for sec in jitter127.LAGS if sec!=60}}


def simulate():
    settings=rules()
    cache={(sc,arm):{} for sc in settings for arm in ARMS}
    trades=[]
    slices=[]
    for day,asset,book,at,tick,vol in selection():
        for arm in ARMS:
            spec=x.policy(arm,vol)
            for sc,rule in settings.items():
                tx,orders=x.execute(book,at,tick,rule,spec)
                cache[sc,arm].setdefault(day,[]).append((asset,at,tx))
                if sc in SCENARIOS:
                    key=sc,arm,day,asset
                    details=(tx.paid,tx.qty,tx.price,tx.trigger,tx.last,tx.reason,tx.net,tx.left) if tx else (None,)*8
                    trades.append((*key,at,vol,spec.cap,np.mean(spec.drops),*details))
                    slices.extend((*key,*order) for order in orders)
    return cache,trades,slices


def evaluate(window,cache,report,daily):
    days=WINDOWS[window]
    previous=report["periods"][window]["arms"]
    results={}
    passed=True
    for sc in SCENARIOS:
        pnl={}
        arms={}
        for arm in ARMS:
            events=cache[sc,arm]
            stats,net,_=x.account(days,events)
            skip=sorted(net,key=net.get,reverse=True)[:3]
            alt,ex,_=x.account(days,events,skip)
            if arm=="original" and sc!="thin":
                old=previous["grid_60_60" if sc=="normal" else "grid_180_180"]
                s.same(stats,old["all"])
                s.same(alt,old["ex3"])
            if arm=="thirds":
                passed=passed and all(st["active"]>=30 and st["net"]>0 and not (st["halt"] or st["residual"])
                                      for st in (stats,alt))
            arms[arm]=dict(all=stats,ex3=alt,removed=skip)
            pnl[arm]=np.asarray(list(net.values()))
            for tag,path in (("all",net),("ex3",ex)):
                daily.extend((window,sc,arm,tag,day,v) for day,v in path.items())
        bounds=bootstrap(pnl["thirds"],pnl["original"])
        bounds["vs_original"]=bounds.pop("vs_price")
        for arm,prev in zip(ARMS[1:],ARMS[:-1],strict=True):
            bounds[arm]=bootstrap(pnl[arm],pnl[prev])["vs_price"]
        if sc=="normal":
            passed=passed and min(bounds["vs_cash"]["low"],bounds["vs_original"]["low"])>0
        results[sc]=dict(arms=arms,bounds=bounds)
        print(window,sc,[(k,round(v["all"]["net"],2),round(v["ex3"]["net"],2)) for k,v in arms.items()],flush=True)
    return dict(scenarios=results,passed=bool(passed))


def stability(total):
    dif=np.abs(np.diff(np.asarray(total)))
    return dict(mean=float(dif.mean()),median=float(np.median(dif)),worst=float(dif.max()),
            worst_start=int(jitter127.LAGS[dif.argmax()]),at60=float(total[31]-total[30]))


def sensitivity(window,cache,original,rows):
    results={}
    for arm in ARMS:
        mapping={lag:cache["normal" if lag==60 else str(lag),arm] for lag in jitter127.LAGS}
        summary,values=jitter127.summarize(WINDOWS[window],mapping)
        if arm=="original":
            for lag,net,ex,n,stops,halt in values:
                row=original[window,lag]
                check.match(net,float(row["net"]))
                check.match(ex,float(row["ex3"]))
                m.check((n,stops,halt)==(int(row["fills"]),int(row["stops"]),row["halt"]),"Delay mismatch")
        rows.extend((window,arm,*row) for row in values)
        summary["adjacent"]=stability([row[1] for row in values])
        results[arm]=summary
    return results


def run():
    code=version()
    report=x.evidence()
    ROOT.mkdir(exist_ok=True,parents=True)
    cache,trades,slices=simulate()
    daily=[]
    lags=[]
    periods={}
    with (z.ROOT/"jitter.csv").open(newline="") as src:
        original={(row["window"],int(row["latency"])):row for row in csv.DictReader(src)}
    for window in WINDOWS:
        result=evaluate(window,cache,report,daily)
        jitter=sensitivity(window,cache,original,lags)
        result["sensitivity"]=jitter
        primary=jitter["thirds"]
        result["passed"]=bool(result["passed"] and primary["bands"]["30"]["positive_ex3"]==61
              and primary["adjacent"]["mean"]<jitter["original"]["adjacent"]["mean"] and not primary["halts"])
        periods[window]=result
    m.save_csv(ROOT/"trades.csv","scenario arm day asset at vol cap width paid qty price trigger last reason net left",trades)
    m.save_csv(ROOT/"sales.csv","scenario arm day asset decided thirds_or_whole begin end_exclusive qty received",slices)
    m.save_csv(ROOT/"daily.csv","window scenario arm sample day net",daily)
    m.save_csv(ROOT/"jitter.csv","window arm latency net ex3 fills stops halt",lags)
    m.check(version()==code,"Mixed input versions")
    result=dict(code=code,periods=periods,passed=all(k["passed"] for k in periods.values()),
                files={k:m.digest(ROOT/k) for k in ("trades.csv","sales.csv","daily.csv","jitter.csv")})
    m.atomic(ROOT/"result.json",json.dumps(result,indent=2,allow_nan=False))


if __name__=="__main__":
    m.lower_priority()
    run()
