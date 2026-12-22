"""Verify the entry rank, seller features and uncropped trades for every selected pair."""
from functools import lru_cache
import numpy as np
import execution135 as e
import selection110 as s
import shadow139 as sale
import fills141 as simulator
from execution135 import m,a
from selection110 import panel

ROOT=m.BASE/"reports/markets142"
LOAD=a.ready94.load
WINDOWS=e.prior.WINDOWS


def version():
    return dict(s.version(),**{k:m.digest(m.BASE/k) for k in (
        "markets142.py","plan142.json","shadow139.py","paths134.py","liquidate134.py",
        "execution135.py","fills141.py","size111.py","performance95.py","reports/paths134/fit.json",
        "reports/selection110/result.json","reports/size135/result.json","reports/size135/audit.json")})


def read():
    m.check(LOAD(s.OUT/"result.json")["inputs"]==s.version() and
            LOAD(e.ROOT/"audit.json")["source"]==m.digest(e.ROOT/"result.json"),"Invalid controls")
    meta=LOAD(s.OUT/"panel.json")
    events=LOAD(s.OUT/"selection.json")
    m.check(meta["inputs"]==panel.version() and meta["selection"]==m.digest(s.OUT/"selection.json"),
            "Invalid ranking")
    schedule,original,models,early,files=e.prior.r.inputs()
    archive=panel.inventory()
    p=sale.p
    data=LOAD(p.b.h.archive.ROOT/"signals.json")["archives"]
    verified=p.a.panel.verified()
    books={}
    x={}
    total=0
    f=e.prior.r.f
    for month in sorted(set(d[:7] for d in events)):
        days=[d for d in p.TEST if d.startswith(month)]
        block=p.b.h.load_month(month,days,data,verified)
        for day,raw in zip(days,block,strict=True):
            if day not in events:
                continue
            t,idx=schedule[day]["broad3"]
            rank,_=panel.cohort(raw[t-20:t])
            m.check(rank==events[day]["rank"] and t==events[day]["minute"] and rank[0]==m.ASSETS[idx],
                    "Different original recommendation")
            for j,asset in enumerate(rank[:4]):
                key=day,t,asset
                features=sale.features(raw,key)
                if j==0:
                    for k,v in features.items():
                        np.testing.assert_allclose(v,original[k],rtol=1e-10,atol=1e-10)
                x.update(features)
                bars=raw[:,m.ASSETS.index(asset)]
                if day in WINDOWS["old_usdc"]:
                    path=f.path(day,asset)
                    if path.name in early:
                        m.check(early[path.name][0]==archive[day,asset]["digest"],"Different trade feed")
                        book=f.tape.read(path,day,asset,early[path.name])
                    else:
                        book=panel.original(archive[day,asset],bars)
                else:
                    book=e.r.tape.read(day,asset,files)
                np.testing.assert_array_equal(book.close,bars[:,3])
                size=len(book.buy.times)+len(book.sell.times)
                m.check(size==int(bars[:,6].sum()),"Truncated tape")
                total+=size
                books[day,asset]=book
            if len(books)%40==0:
                print("full tapes",len(books),total,flush=True)
    m.check(len(books)==220 and len(x)==220*len(p.AGES),"Incomplete schedule")
    @lru_cache(None)
    def fetch(day,asset,cap,scenario,name):
        key=day,events[day]["minute"],asset
        return simulator.checked(books[day,asset],cap,e.RULES[scenario],name,key,x,models)
    return events,fetch,total


if __name__=="__main__":
    m.lower_priority()
    print(read()[2])
