"""Post-hoc sensitivity only. Never feed overlapping outcomes back into the fixed model."""
import csv
import json
import numpy as np
import learn106 as l
from learn106 import ROOT,m,s,r,a


def compare(x,y):
    x,y=np.asarray(x),np.asarray(y)
    m.check(len(x)>0 and x.shape==y.shape and np.isfinite([x,y]).all(),"Unpaired outcomes")
    return dict(n=len(x),different_wins=int(((x>0)!=(y>0)).sum()),
                mean_absolute_difference=float(np.mean(abs(x-y))),first=float(x.sum()),second=float(y.sum()))


def run():
    data=s.load()
    result=a.ready94.load(ROOT/"result.json")
    frozen=a.ready94.load(ROOT/"model.json")
    m.check(result["inputs"]==frozen["inputs"]==l.version() and
            m.digest(ROOT/"model.json")==result["model"] and m.digest(ROOT/"outcomes.csv")==result["outcomes"],
            "Unverified predictions")
    train=list(l.samples(data["old_usdt"],"USDT"))
    test=list(l.samples({**data["old_usdc"],**data["prints"]},"USDC"))
    model=l.fit(train)
    m.check(model==frozen["model"],"Changed model")
    net,prob=l.predict(test,model)
    with (ROOT/"outcomes.csv").open(newline="") as src:
        rows=list(csv.DictReader(src))
    for (day,t,asset,_,_),v,u,row in zip(test,net,prob,rows,strict=True):
        m.check((day,t,asset)==(row["day"],int(row["minute"]),row["asset"]) and
                (v,u)==(float(row["expected"]),float(row["probability"])),"Changed outcome key")
    actual=np.array([float(row["realized"]) for row in rows])
    variants=np.stack([l.predict(test,l.fit(train[:i]+train[i+1:]))[0] for i in range(len(train))])
    changed=((variants>0)!=(net>0))
    mask=prob<.75
    subset=dict(n=int(mask.sum()),mse=float(np.mean((actual[mask]-net[mask])**2)),
                base_mse=float(np.mean((actual[mask]-model["base_net"])**2)))
    info=a.ready94.load(s.ROOT/"signals.json")
    paired=[]
    proxy=[]
    records=[]
    for i,(day,t,asset,_,_) in enumerate(test):
        usdc=(data["old_usdc"] if day<s.START else data["prints"])[day]["signal"]
        candle=r.raw_event("USDC",day,usdc)
        approx=l.value(r.minutes(candle),t,asset)
        proxy.append(approx)
        usdt=None
        if day<s.START:
            other=data["old_usdt"][day]["signal"]
            path=s.minute_spot.ROOT/f"{asset}USDT-1m-{day[:7]}.zip"
            m.check(m.digest(path)==info["archives"][path.name],"Changed USDT candles")
            panel=s.minute_spot.read(asset,day[:7]).reshape(-1,1440,8)[int(day[-2:])-1]
            usdt=l.value(r.minutes(panel),t,asset)
            same=bool(other and (other["immediate"],other["asset"])==(t,asset))
            paired.append((usdt,approx,actual[i],bool(other),same))
        records.append([day,asset,t,actual[i],approx,usdt,int(changed[:,i].sum())])
    usdt,approx,prints,overlap,same=zip(*paired)
    m.save_csv(ROOT/"sensitivity.csv","day asset minute usdc_prints usdc_minutes usdt_minutes flips",records)
    study=dict(source=m.digest(ROOT/"result.json"),review=m.digest(m.BASE/"transfer106.py"),
        table=m.digest(ROOT/"sensitivity.csv"),below75=subset,
        unstable_days=int(changed.any(0).sum()),max_flips_in_fit=int(changed.sum(1).max()),
        differing_fits=int(changed.any(1).sum()),overlap=sum(overlap),same=sum(same),
        quote_proxy_vs_usdc_proxy=compare(usdt,approx),quote_proxy_vs_prints=compare(usdt,prints),
        usdc_proxy_vs_prints=compare(proxy,actual))
    m.atomic(ROOT/"sensitivity.json",json.dumps(study,indent=2,allow_nan=False))
    print(study)


if __name__=="__main__":
    m.lower_priority()
    run()
