"""Train only on USDT. Persist screening decisions before any USDC execution."""
import csv
import json
import numpy as np
import recovery131 as model
import regime157 as g
from regime157 import ROOT,m,LOAD,MODELS,FIELDS


def version():
    return dict(g.version(),**{k:m.digest(m.BASE/k) for k in ("fit157.py","reports/regime157/input.json")})


def read(name):
    with (ROOT/name).open(newline="",encoding="utf-8-sig") as file:
        reader=csv.DictReader(file)
        m.check(len(reader.fieldnames)==len(set(reader.fieldnames)),"Duplicate CSV columns")
        return list(reader)


def column(rows,k):
    return np.array([float(r[k]) for r in rows])


def matrix(rows,name):
    return np.column_stack([column(rows,k) for k in (FIELDS if name=="regime" else FIELDS[:2])])


def fit(rows,limit):
    m.check(len(rows)>0 and all("2021-01-01"<=r["day"]<=limit<=g.END for r in rows),"Training leak")
    w=column(rows,"weight")
    return {name:{k:model.solve(matrix(rows,name),column(rows,k),w,k=="win") for k in ("win","value")}
            for name in MODELS}


def predict(rows,models):
    return {name:{k:model.predict(mod,matrix(rows,name)) for k,mod in pair.items()} for name,pair in models.items()}


def metrics(pred,normal,late,weight):
    def avg(x):
        return float(np.average(x,weights=weight))
    def brier(y):
        return avg((pred["win"]-(y>0))**2)
    take=pred["value"]>0
    return dict(count=len(normal),taken=int(take.sum()),mean_p=avg(pred["win"]),
                actual=(avg(normal>0)+avg(late>0))/2,normal_brier=brier(normal),
                mixture_brier=(brier(normal)+brier(late))/2,
                taken_mean=avg(np.where(take,(normal+late)/2,0.)),
                all_mean=avg((normal+late)/2))


def run():
    code=version()
    data=LOAD(ROOT/"input.json")
    m.check(data["code"]==g.version() and all(m.digest(ROOT/k)==v for k,v in data["data"].items()),"Input drift")
    rows=read("training.csv")
    test=read("signals.csv")
    tr=[r for r in rows if r["day"]<"2023"]
    val=[r for r in rows if r["day"]>="2023"]
    validation=predict(val,fit(tr,"2022-12-31"))
    checks={k:metrics(pred,column(val,"normal"),column(val,"late"),column(val,"weight"))
            for k,pred in validation.items()}
    models=fit(rows,g.END)
    m.check(min(r["day"] for r in test)>"2024-03-31" and len(test)==55,"Wrong clocks")
    preds=predict(test,models)
    decisions=[]
    for i,r in enumerate(test):
        for name,pair in preds.items():
            decisions.append((r["day"],r["minute"],r["asset"],name,pair["win"][i],pair["value"][i],
                              int(pair["value"][i]>0)))
    m.save_csv(ROOT/"decisions.csv","day minute asset model probability value take",decisions)
    sizes=[(len(v),len(set(r["day"] for r in v))) for v in (tr,val,rows)]
    m.check(code==version(),"Model drift")
    info=dict(code=code,decisions=m.digest(ROOT/"decisions.csv"),sizes=sizes,checks=checks,models=models)
    m.atomic(ROOT/"model.json",json.dumps(info,indent=2,allow_nan=False))
    print(sizes,checks,{name:sum(v["value"]>0) for name,v in preds.items()})


if __name__=="__main__":
    m.lower_priority()
    run()
