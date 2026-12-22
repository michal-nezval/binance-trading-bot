"""Observed protective exit by 240m, conditional on a purchase actually filling."""
import json
import numpy as np
import seller123 as z
import labels113
from seller123 import K,a,u,o,m,d,H,data

ROOT=m.BASE/"reports/entry125"


def version():
    return dict(z.version(),**{k:m.digest(m.BASE/k) for k in ("plan125.json","labels125.py",
        "reports/alerts124/audit.json","reports/alerts124/result.json","labels113.py","waves113.py")})


def targets(raw,marks):
    sc=o.SCENARIOS.index("normal")
    deadline,price,qty=(raw[k][sc,:K] for k in ("deadline","price","qty"))
    filled=qty>0
    cap=(np.arange(K)+H)*o.f.STEP
    m.check(len(marks)==o.N and cap[-1]==o.f.END,"Unexpected sale clock")
    hit=(deadline<=cap)&(deadline<o.f.END)
    if marks[-1]<=price[-1]*(1-o.f.PLAN["stop"]):
        hit[-1]=True
    return np.where(filled,hit.astype(np.int8),-1)


def run():
    code=version()
    before=ROOT.parent/"alerts124"
    m.check(a.ready94.load(before/"audit.json")["source"]==m.digest(before/"result.json"),"Changed previous test")
    archive=data.Archive()
    net=u.w.labels()
    status=np.full(net.shape,-2,dtype=np.int8)
    for di,day in enumerate(a.DAYS):
        for k in range(d.W):
            raw=archive.outcome(di,k)
            np.testing.assert_array_equal(labels113.extract(raw),net[di,:,k])
            status[di,:,k]=targets(raw,archive.marks[di,k])
        if di%100==99:
            print("Loaded",di+1,flush=True)
    m.check(np.isin(status,[-1,0,1]).all() and (net[status<0]==0.).all() and
            version()==code and archive.ready==a.verified(),"Incomplete sample")
    ROOT.mkdir(exist_ok=True,parents=True)
    sha=d.train95.save(ROOT/"labels.npz",days=a.DAYS,assets=m.ASSETS,status=status)
    info=dict(code=code,sha=sha,ready=archive.ready,filled=int((status>=0).sum()),stops=int((status>0).sum()))
    m.atomic(ROOT/"labels.json",json.dumps(info,indent=2))
    print(info["filled"],info["stops"])


def read():
    info=a.ready94.load(ROOT/"labels.json")
    path=ROOT/"labels.npz"
    m.check(info["sha"]==m.digest(path) and info["ready"]==a.verified() and
            info["code"]==version(),"Bad source")
    with np.load(path,allow_pickle=False) as src:
        m.check(tuple(src["days"])==a.DAYS and tuple(src["assets"])==m.ASSETS,"Bad clocks")
        return src["status"]


if __name__=="__main__":
    m.lower_priority()
    run()
