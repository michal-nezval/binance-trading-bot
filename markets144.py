"""Uncropped print sources for repeat trades."""
from functools import lru_cache
import csv
import json
import numpy as np
import fills141 as simulator
import old122
import stream144 as s
from stream144 import m,e,p,f,ROOT,LOAD,WINDOWS,z

def version():
    return dict(s.version(),**{k:m.digest(m.BASE/k) for k in ("archives144.py","markets144.py","fills141.py",
        "execution135.py","size111.py","capacity111.py","old122.py","performance95.py","reports/hour143/fit.json",
        "reports/repeat144/signals.json","reports/repeat144/archives.json")})


def prepare():
    events,x=s.read()
    fit=LOAD(z.ROOT/"fit.json")
    m.check(fit["code"]==f.version() and all(m.digest(z.ROOT/k)==v for k,v in fit["files"].items()),
            "Changed training")
    info=LOAD(ROOT/"archives.json")
    m.check(info["code"]==m.digest(m.BASE/"archives144.py") and info["source"]==m.digest(ROOT/"signals.json")
            and info["sha"]==m.digest(ROOT/"archives.csv"),"Changed archive")
    with (ROOT/"archives.csv").open(newline="") as src:
        rows={(r["day"],r["asset"]):r for r in csv.DictReader(src)}
    m.check(list(rows)==s.jobs(events) and len(rows)==info["files"],"Missing days")
    models=dict(slow=fit["models"],fast=LOAD(p.ROOT/"fit.json")["models"])
    prior=e.prior.r.f
    early=prior.manifest()
    files=e.r.tape.manifest()
    hashes=LOAD(f.FILES)["archives"]
    books={}
    for d,g in events.items():
        for t,origin,k,*_ in g:
            if (d,k) in books:
                continue
            if d in WINDOWS["old_usdc"]:
                path=prior.path(d,k)
                row=rows[d,k]
                if path.name in early:
                    m.check(row["digest"]==early[path.name][0],"Changed old market")
                    book=prior.tape.read(path,d,k,early[path.name])
                else:
                    _,book=old122.load(row,hashes)
            else:
                book=e.r.tape.read(d,k,files)
            books[d,k]=book
    total=sum(len(b.buy.times)+len(b.sell.times) for b in books.values())
    @lru_cache(None)
    def fetch(d,t,origin,k,cap,sc,name):
        return simulator.checked(books[d,k],cap,e.RULES[sc],name,(d,t,k),x[origin],models[origin])
    return events,fetch,total
