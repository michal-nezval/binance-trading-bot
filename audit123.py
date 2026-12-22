"""Reconstruct every reached decision directly from verified marks and the frozen purchases."""
import json
import numpy as np
import score123 as r
from replay123 import z,data,ROOT,a,m,o,u,STEP
from seller123 import pos


def reconstruct(marks,at,paid,qty,scenario,times):
    b=at//STEP
    t=np.asarray(times,dtype=int)//STEP
    delay,_,buy,sell=o.f.rates(scenario)
    entry=paid/buy/qty
    m.check((t*STEP==times).all() and (t>b).all() and (t<b+z.H).all() and
            at+delay<times[0],"Bad decision clock")
    seen=marks[b:int(t[-1])]
    mark=seen[t-b-1]
    change=mark/entry-1
    m.check((seen>entry*(1-o.f.PLAN["stop"])).all(),"Already stopped")
    return np.column_stack((np.log1p((t-b)*STEP),np.full(len(t),paid/o.f.TICKET),
          qty*mark*sell/paid-1,change,mark/np.maximum.accumulate(seen)[t-b-1]-1,
          mark/np.minimum.accumulate(seen)[t-b-1]-1,change+o.f.PLAN["stop"],
          o.f.END-t*STEP)).astype(np.float32)


def run():
    report=a.ready94.load(ROOT/"result.json")
    m.check(report["source"]==m.digest(ROOT/"ev.json") and report["code"]==m.digest(m.BASE/"score123.py"),
            "Wrong result")
    fit=a.ready94.load(ROOT/"fit.json")
    archive=data.Archive()
    m.check(fit["ready"]==archive.ready and fit["code"]==z.version(),"Different input evidence")
    groups,history=r.inputs()
    total=0
    count=0
    for train,cal,test in u.folds():
        start=a.DAYS[test.start]
        item=fit["folds"][start]
        m.check(item["fit_last"]==a.DAYS[train.stop-1] and item["cal_last"]==a.DAYS[cal.stop-1] and
                train.stop+1==cal.start and cal.stop+1==test.start,"Wrong cutoff")
        model=z.Seller(start,item["hashes"])
        scale=a.Calibration(**item["scale"])
        features=[]
        expected=[]
        for idx,g in groups.items():
            _,day,sc,minute,asset,cap=idx
            if day not in a.DAYS[test]:
                continue
            count+=1
            base=g["four"]
            path=history[idx]
            if not path:
                continue
            di=a.DAYS.index(day)
            k=m.ASSETS.index(asset)
            times=np.array([v[0] for v in path])
            state=reconstruct(archive.marks[di,k],int(minute),float(base["paid"]),float(base["qty"]),sc,times)
            ix=data.index(di,times//STEP,k)
            fields=np.column_stack((archive.price[ix],archive.levels[ix]))[:,u.IDS]
            features.append(np.column_stack((fields,state)))
            expected.extend((p,e) for _,p,e,_ in path)
        p,ev=model.evaluate(np.vstack(features),scale)
        np.testing.assert_allclose(np.column_stack((p,ev)),expected,atol=1e-12,rtol=0.)
        total+=len(p)
    m.check(count==len(groups) and total==sum(map(len,history.values())),"Lost decisions")
    audit=dict(orders=count,decisions=total,source=m.digest(ROOT/"result.json"),code=m.digest(m.BASE/"audit123.py"))
    m.atomic(ROOT/"audit.json",json.dumps(audit,indent=2))
    print(audit)


if __name__=="__main__":
    m.lower_priority()
    run()
