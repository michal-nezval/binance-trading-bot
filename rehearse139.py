"""Reproduce the audited historical totals before starting prospective observation."""
import json
import numpy as np
import shadow139 as s
from shadow139 import e,m,p,upstream


def run():
    blocks,books,original,models=e.inputs()
    expected=json.loads((e.ROOT/"result.json").read_text())["groups"]["combined"]
    states={}
    counts=dict.fromkeys(s.CASES,0)
    controls={}
    files=p.a.ready94.load(p.b.h.archive.ROOT/"signals.json")["archives"]
    verified=p.a.panel.verified()
    for month in sorted(set(day[:7] for day in books)):
        days=sorted(day for day in p.TEST if day.startswith(month))
        panel=p.b.h.load_month(month,days,files,verified)
        for day,raw in zip(days,panel,strict=True):
            if day not in books:
                continue
            book,key=books[day]
            x=s.features(raw,key)
            for k,v in x.items():
                np.testing.assert_allclose(v,original[k],rtol=1e-10,atol=1e-10)
            states={label:s.step(states.get(label),*case,key,book,x,models) for label,case in s.CASES.items()}
            for label,res in states.items():
                counts[label]+=int(bool(res["trade"]))
            for sc in s.w.o.SCENARIOS:
                proposal=dict(asset=key[2],minute=key[1])
                controls[sc]=upstream.account(m.stamp(day),sc,proposal,book,controls.get(sc))
                s.compare(states["125_hour_"+sc],controls[sc])
    for label,(size,name,sc) in s.CASES.items():
        ref=expected[sc]["arms"][name][str(size)]["standard"]
        res=states[label]
        e.match(res["cash"]-s.INITIAL,ref["net"])
        e.match(res["drawdown"]*100,ref["drawdown_pct"])
        m.check(counts[label]==ref["filled"] and res["halt"]==ref["halt"],"Mismatch "+label)
    print("verified",len(books),"events",len(states),"accounts",counts[s.MAIN],"fills",
          states[s.MAIN]["cash"]-s.INITIAL,flush=True)


if __name__=="__main__":
    run()
