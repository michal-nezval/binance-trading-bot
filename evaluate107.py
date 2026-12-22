"""Paired replay of 1% dips using only the locked signal and the original USDC tape."""
import csv
import json
import numpy as np
import fit107 as f
from fit107 import m,o,s,r,e,a,ROOT


def load():
    doc=a.ready94.load(ROOT/"model.json")
    path=ROOT/"predictions.csv"
    m.check(doc["inputs"]==f.version() and doc["forecasts"]==m.digest(path)
            and doc["train"]==m.digest(ROOT/"train.csv"),"Changed forecasts")
    schedule=f.schedule()
    days=s.dates(s.START,s.END)
    events={day:dict(signal=schedule.get(day),excluded=False) for day in days}
    with path.open(newline="") as stream:
        rows=list(csv.DictReader(stream))
    m.check([row["day"] for row in rows]==[day for day in days if day in schedule],"Incomplete forecast dates")
    with (ROOT/"train.csv").open(newline="") as stream:
        train=[(row["day"],int(row["minute"]),row["asset"],
                np.array([float(row[k]) for k in doc["columns"]]),float(row["net"]))
               for row in csv.DictReader(stream)]
    m.check([(d,k) for d,t,k,x,y in train]==f.src.jobs() and f.fit(train)==doc["model"],
            "The stored model does not reproduce from training days")
    x=[(row["day"],int(row["minute"]),row["asset"],
        np.array([float(row[k]) for k in doc["columns"]]),None) for row in rows]
    net,prob=f.predict(x,doc["model"])
    predictions={}
    for i,row in enumerate(rows):
        day=row["day"]
        sig=schedule[day]
        v,u=float(row["expected"]),float(row["probability"])
        m.check((int(row["minute"]),row["asset"])==(sig["immediate"],sig["asset"]) and
                np.isfinite(v) and 0<=u<=1 and int(row["accept"])==int(v>0)
                and (v,u)==(net[i],prob[i]),"Bad forecast")
        predictions[day]=(v,u)
    return doc,events,predictions


def compare(accounts):
    out={}
    for sc in o.SCENARIOS:
        stats={}
        for arm in ("immediate","learned"):
            stats[arm]={kind:dict(**acc.summary(),omitted=list(acc.excluded),
                        stops=sum(t.reason=="risk" for *_,t in acc.ledger),oct10=acc.daily.get(r.OUTLIER))
                        for (name,k,kind),acc in accounts.items() if name==arm and k==sc}
        baseline=list(accounts["immediate",sc,"standard"].daily.values())
        chosen=list(accounts["learned",sc,"standard"].daily.values())
        bounds=r.perf.bootstrap(chosen,baseline)
        bounds["vs_immediate"]=bounds.pop("vs_price")
        out[sc]=dict(arms=stats,bounds=bounds,
                     control_cash=r.perf.bootstrap(baseline,np.zeros(len(chosen)))["vs_cash"])
    return out


def benchmark(hashes):
    def close(day):
        return float(f.raw_day(day,"BTC",f.candle_hash(hashes,day,"BTC"))[-1,3])
    start=close(f.CUT)
    end=close(s.dates(s.START,s.END)[-1])
    _,_,buy,sell=o.f.rates("normal")
    net=end*sell/(start*buy)-1
    return dict(start=start,end=end,btc_ticket=o.f.TICKET*net,btc_full=r.q.INITIAL*net,cash=0.)


def run():
    doc,events,forecasts=load()
    frozen=m.digest(ROOT/"model.json")
    hashes=a.ready94.load(s.ROOT/"signals.json")["archives"]
    files=r.tape.manifest()
    markets={}
    rows=[]
    total=0
    for day,(v,u) in forecasts.items():
        sig=events[day]["signal"]
        asset,t=sig["asset"],sig["immediate"]
        key=day+"-"+asset+".npz"
        m.check(files[key][1]==f.candle_hash(hashes,day,asset),"Tape/candle mismatch")
        book=markets[day]=r.tape.read(day,asset,files)
        total+=len(book.buy.times)+len(book.sell.times)
        y=e.l.value(book,t,asset)
        alt=e.audit99.reprice(book,"normal",t,o.f.TICKET)
        e.audit99.match(y,alt["net"] if alt else 0.)
        rows.append((day,t,asset,v,u,y))
    metrics=e.diagnostics(rows,doc["model"])
    m.save_csv(ROOT/"outcomes.csv","day minute asset expected probability realized",rows)
    accounts=e.replay(events,markets,forecasts)
    checked=e.audit(accounts,events,markets,forecasts)
    groups={"combined":compare(accounts)}
    issues=e.failures(groups,metrics)
    baseline=benchmark(hashes)
    m.check(files==r.tape.manifest() and frozen==m.digest(ROOT/"model.json") and doc["inputs"]==f.version(),
            "Changed inputs")
    results=dict(model=frozen,prints=total,groups=groups,diagnostics=metrics,benchmark=baseline,
                 checked=checked,files=r.save_ledgers({"combined":accounts},ROOT),
                 outcomes=m.digest(ROOT/"outcomes.csv"),failed=issues,passed=not issues)
    m.atomic(ROOT/"result.json",json.dumps(results,indent=2,allow_nan=False))
    for sc,row in groups["combined"].items():
        for arm,stats in row["arms"].items():
            print(sc,arm,stats["standard"]["filled"],*(round(x["net"],3) for x in stats.values()))
    print("checked",checked,"prints",total,"failed",issues)


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"evaluate107.lock") as locked:
        if locked:
            run()
