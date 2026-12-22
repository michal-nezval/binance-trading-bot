"""Persist both timing choices before calculating results on the later USDC tape."""
import csv
import json
import numpy as np
import flow109 as b
from flow109 import ROOT,f,x,r,s,m,a,o

ORIGINAL_FORECASTS="7f090d4a0e776d0cdbbffd24da6d109d9910224494be3b5060c2d0252db38ca5"


def models():
    doc=a.ready94.load(ROOT/"models.json")
    m.check(doc["inputs"]==b.inputs() and doc["train"]==m.digest(ROOT/"train.csv"),"Changed training inputs")
    with (ROOT/"train.csv").open(newline="") as src:
        train=[(v["day"],int(v["minute"]),v["asset"],np.array([float(v[k]) for k in doc["columns"]]),
                float(v["difference"])) for v in csv.DictReader(src)]
    m.check(len(train)==284 and b.fit(train)==doc["models"],"Cannot reproduce training")
    return doc["models"]


def events():
    data=s.load()["prints"]
    dips=f.schedule()
    mild={day:dict(signal=dips.get(day),excluded=False) for day in data}
    m.check(list(data)==list(s.dates(s.START,s.END)) and len(data)==539 and
            sum(bool(v["signal"]) for v in data.values())==20 and
            sum(bool(v["signal"]) for v in mild.values())==275,"Wrong USDC selection")
    return dict(shocks=data,dips=mild)


def observed(events,files,hashes):
    examples=[]
    for day,item in sorted(events.items(),key=lambda i:((i[1]["signal"] or {}).get("asset",""),i[0])):
        ev=item["signal"]
        if not ev:
            continue
        k,t=ev["asset"],ev["immediate"]
        h=f.candle_hash(hashes,day,k)
        m.check(files[day+"-"+k+".npz"][1]==h,"Trade tape does not match candles")
        raw=f.raw_day(day,k,h)
        tape=r.tape.read(day,k,files)
        v=b.observation(ev,raw,tape)
        examples.append((day,t,k,v,None))
    examples.sort(key=lambda r:r[0])
    return examples


def version():
    return dict(model=m.digest(ROOT/"models.json"),code=m.digest(m.BASE/"choice109.py"),
                evaluation=m.digest(m.BASE/"evaluate109.py"))


def run():
    code=version()
    fitted=models()
    if (ROOT/"choices.json").exists():
        old=a.ready94.load(ROOT/"choices.json")
        m.check(old["source"]==code and old["digest"]==m.digest(ROOT/"predictions.csv"),"Changed choices")
        return
    files=r.tape.manifest()
    hashes=a.ready94.load(s.ROOT/"signals.json")["archives"]
    rows=[]
    for key,grid in events().items():
        examples=observed(grid,files,hashes)
        pred=b.predict(examples,fitted)
        for (day,t,k,v,_),bars,flow in zip(examples,pred["bars"],pred["flow"],strict=True):
            rows.append((key,day,t,k,*v,*bars,*flow))
        print(key,len(examples),"early",sum(row[2] for row in pred["flow"]),flush=True)
    file=ROOT/"predictions.csv"
    m.save_csv(file,"population day minute asset "+b.FEATURES+
               " bars_net bars_prob bars_early flow_net flow_prob flow_early",rows)
    m.check(r.tape.manifest()==files and version()==code and m.digest(file)==ORIGINAL_FORECASTS,
            "Changed predictions after audit correction")
    m.atomic(ROOT/"choices.json",json.dumps(dict(source=code,digest=m.digest(file)),indent=2))


def load():
    source=a.ready94.load(ROOT/"choices.json")
    file=ROOT/"predictions.csv"
    m.check(source["source"]==version() and source["digest"]==m.digest(file),"Missing forecast integrity")
    fitted=models()
    with file.open(newline="") as src:
        rows=list(csv.DictReader(src))
    grids=events()
    checks={}
    m.check(len(rows)==295,"Unexpected number of decisions")
    for pop,grid in grids.items():
        subset=[row for row in rows if row["population"]==pop]
        samples=[(row["day"],int(row["minute"]),row["asset"],
                  np.array([float(row[k]) for k in b.FEATURES.split()]),None) for row in subset]
        m.check([v[:3] for v in samples]==[(d,v["signal"]["immediate"],v["signal"]["asset"])
                for d,v in grid.items() if v["signal"]],"Bad test alignment")
        pred=b.predict(samples,fitted)
        for arm,values in pred.items():
            for row,(net,prob,early) in zip(subset,values,strict=True):
                m.check((net,prob,str(early))==(float(row[arm+"_net"]),float(row[arm+"_prob"]),row[arm+"_early"]),
                        "Cannot reproduce prediction")
        checks[pop]={item[0]:dict(bars=v1,flow=v2) for item,v1,v2 in zip(samples,pred["bars"],pred["flow"],strict=True)}
    return grids,checks,fitted


if __name__=="__main__":
    m.lower_priority()
    with m.single_instance(m.ROOT/"choice109.lock") as locked:
        if locked:
            run()
